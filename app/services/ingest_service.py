from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable

from app.domain.canonical import CanonicalRecord
from app.domain.common import RecordReference
from app.domain.enums import RecordType
from app.domain.ingest import IngestRecord
from app.services.canonicalization_service import CanonicalizationService
from app.services.contracts import CanonicalRecordContract, IngestEnvelopeContract
from app.services.errors import (
    CanonicalPromotionBlockedError,
    ChecksumMismatchError,
    ParserFailureError,
    PolicyCheckFailedError,
    SchemaUnknownError,
)
from app.services.replay_service import ReplayVerificationService
from app.services.validation_pipeline import ValidationPipeline
from app.services.raw_store import RawArtifact, RawStoreService
from app.policy import PolicyContext
from app.trust_plane import TrustPlaneGateway
from app.services.observability_service import ObservabilityService


@dataclass(frozen=True)
class IngestEnvelope:
    raw_artifact: RawArtifact
    ingest_record: IngestRecord
    canonical_record: CanonicalRecord


class IngestService:
    def __init__(
        self,
        *,
        raw_store: RawStoreService | None = None,
        canonicalization_service: CanonicalizationService | None = None,
        trust_plane: TrustPlaneGateway | None = None,
        lineage_service=None,
        policy_evaluator=None,
        parser: Callable[[bytes, str], dict[str, Any]] | None = None,
        validation_pipeline: ValidationPipeline | None = None,
        observability_service: ObservabilityService | None = None,
    ) -> None:
        self.raw_store = raw_store or RawStoreService()
        self.canonicalization_service = canonicalization_service or CanonicalizationService()
        self.trust_plane = trust_plane or TrustPlaneGateway(
            lineage_service=lineage_service,
            policy_evaluator=policy_evaluator,
        )
        self.lineage_service = self.trust_plane.lineage_service
        self.parser = parser or self._default_parser
        self.validation_pipeline = validation_pipeline or ValidationPipeline()
        self.observability_service = observability_service or ObservabilityService()
        self.replay_service = ReplayVerificationService(
            raw_store=self.raw_store,
            canonicalization_service=self.canonicalization_service,
            parser=self.parser,
        )

    def ingest(
        self,
        payload: bytes,
        *,
        media_type: str,
        source_metadata: dict[str, Any],
        canonical_id: str,
        workflow_run_id: str,
        batch_id: str,
        schema_version: str = "v1",
    ) -> IngestEnvelope:
        causation_id = f"wf:{workflow_run_id}:ingest"
        self.observability_service.record_ingest_attempt()
        ctx = self.trust_plane.enforce_completeness(action="ingest")
        with ctx:
            self.trust_plane.append_event(
                "workflow_run.started",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"canonical_id": canonical_id, "causation_id": causation_id},
            )
            ingest_policy = self.trust_plane.evaluate_ingest_access(
                source_metadata=source_metadata,
                context=PolicyContext(
                    tenant_id=str(source_metadata.get("actor_tenant_id", source_metadata.get("tenant_id", "default"))),
                    data_policy_tier=str(source_metadata.get("data_policy_tier", "public")),
                    context_of_use="ingest",
                    actor_id=str(source_metadata.get("actor", "ingest:system")),
                ),
            )
            self.trust_plane.append_event(
                "policy.ingest_access.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": ingest_policy.to_dict(), "causation_id": causation_id},
            )
            if not ingest_policy.allowed:
                raise PolicyCheckFailedError(ingest_policy.reason_code.value)

            transport_validation = self.validation_pipeline.validate_transport(payload=payload, media_type=media_type)
            self.trust_plane.append_event(
                "ingest.transport_validated",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"validation": transport_validation.as_dict(), "causation_id": causation_id},
            )
            if transport_validation.outcome.value == "rejected":
                raise ParserFailureError("transport_validation_failed")

            artifact = self.raw_store.store_raw_bytes(payload, media_type=media_type, source_metadata=source_metadata)
            artifact_ref = RecordReference(record_type=RecordType.SOURCE, record_id=artifact.id)

            stored_payload = self.raw_store.get_payload(artifact)
            observed_hash = hashlib.sha256(stored_payload).hexdigest()
            if observed_hash != artifact.content_hash:
                raise ChecksumMismatchError(f"checksum_mismatch:{artifact.content_hash}:{observed_hash}")

            self.trust_plane.append_event(
                "raw_artifact.stored",
                operation_name="raw_store",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={
                    "content_hash": artifact.content_hash,
                    "media_type": artifact.media_type,
                    "source_metadata": artifact.source_metadata,
                    "causation_id": causation_id,
                },
                output_refs=[artifact_ref],
            )

            try:
                parsed = self.parser(payload, media_type)
            except Exception as exc:  # noqa: BLE001
                self.observability_service.record_parser_failure()
                self.trust_plane.append_event(
                    "ingest.parser_failed",
                    operation_name="ingest_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"error": str(exc), "causation_id": causation_id},
                    input_refs=[artifact_ref],
                )
                raise ParserFailureError(str(exc)) from exc

            structural_validation = self.validation_pipeline.validate_structural_schema(payload=parsed, schema_version=schema_version)
            self.trust_plane.append_event(
                "ingest.structural_schema_validated",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"validation": structural_validation.as_dict(), "causation_id": causation_id},
            )
            try:
                IngestEnvelopeContract(
                    media_type=media_type,
                    source_metadata=source_metadata,
                    schema_version=schema_version,
                    payload=parsed,
                )
            except ValueError as exc:
                self.trust_plane.append_event(
                    "ingest.schema_unknown",
                    operation_name="ingest_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"error": str(exc), "causation_id": causation_id},
                    input_refs=[artifact_ref],
                )
                raise SchemaUnknownError(str(exc)) from exc

            ingest_record = self.canonicalization_service.ingest_from_payload(
                parsed,
                source_record_ref=artifact.id,
                batch_id=batch_id,
                schema_version=schema_version,
            )
            self.trust_plane.append_event(
                "ingest.received",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"schema_version": schema_version, "batch_id": batch_id, "validation": structural_validation.as_dict(), "causation_id": causation_id},
                input_refs=[artifact_ref],
                output_refs=[RecordReference(record_type=RecordType.INGEST, record_id=ingest_record.id)],
            )

            try:
                canonical_record = self.canonicalization_service.canonicalize(
                    ingest_record,
                    canonical_id=canonical_id,
                    workflow_run_id=workflow_run_id,
                    input_artifact_hash=artifact.content_hash,
                )
            except CanonicalPromotionBlockedError as exc:
                self.observability_service.record_canonical_rejection()
                self.trust_plane.append_event(
                    "canonical_record.promotion_blocked",
                    operation_name="canonicalization",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"reason_code": exc.reason_code, "causation_id": causation_id},
                    input_refs=[RecordReference(record_type=RecordType.INGEST, record_id=ingest_record.id)],
                )
                raise
            CanonicalRecordContract(
                canonical_id=canonical_record.canonical_id,
                ingest_record_ref=canonical_record.ingest_record_ref,
                canonical_payload=canonical_record.canonical_payload,
            )
            policy_decisions = canonical_record.metadata.get("policy_decisions", [])
            if not policy_decisions:
                raise PolicyCheckFailedError("missing_policy_artifact:canonicalization.promotion")
            self.trust_plane.append_event(
                "canonical_record.created",
                operation_name=canonical_record.operation_name,
                operation_version=canonical_record.operation_version,
                workflow_run_id=workflow_run_id,
                metadata={"transform_metadata": canonical_record.metadata, "validation_outcome": canonical_record.metadata.get("validation_outcome", "pass"), "causation_id": causation_id},
                input_refs=[RecordReference(record_type=RecordType.INGEST, record_id=ingest_record.id)],
                output_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
            )

            replay_result = self.replay_service.verify(
                canonical_record=canonical_record,
                ingest_record=ingest_record,
                media_type=media_type,
            )
            canonical_record.metadata["replay_verification"] = {
                "matched": replay_result.matched,
                "expected_hash": replay_result.expected_hash,
                "replay_hash": replay_result.replay_hash,
                "drift_reason": replay_result.drift_reason,
            }
            self.observability_service.record_ingest_durability(verified=replay_result.matched)
            self.trust_plane.append_event(
                "ingest.durability_verified",
                operation_name="replay_verification",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"verified": replay_result.matched, "causation_id": causation_id},
                input_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
            )
            workflow_validation = self.validation_pipeline.validate_workflow_fitness(policy_allowed=True, replay_matched=replay_result.matched)
            self.trust_plane.append_event(
                "canonical_record.replay_verified",
                operation_name="replay_verification",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={**canonical_record.metadata["replay_verification"], "validation": workflow_validation.as_dict(), "causation_id": causation_id},
                input_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
                output_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
            )

            self.trust_plane.append_event(
                "workflow_run.completed",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"canonical_record_id": str(canonical_record.id), "causation_id": causation_id},
            )

            return IngestEnvelope(raw_artifact=artifact, ingest_record=ingest_record, canonical_record=canonical_record)

    @staticmethod
    def _default_parser(payload: bytes, media_type: str) -> dict[str, Any]:
        if media_type == "application/json":
            return json.loads(payload.decode("utf-8"))
        return {"raw_payload": payload.decode("utf-8")}
