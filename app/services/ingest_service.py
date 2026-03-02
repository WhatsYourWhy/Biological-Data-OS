from __future__ import annotations

import hashlib
import json
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any, Callable

from app.domain.canonical import CanonicalRecord
from app.domain.common import RecordReference
from app.domain.enums import RecordType
from app.domain.ingest import IngestRecord
from app.policy import PolicyEvaluator
from app.services.canonicalization_service import CanonicalizationService
from app.services.contracts import CanonicalRecordContract, IngestEnvelopeContract
from app.services.errors import (
    CanonicalPromotionBlockedError,
    ChecksumMismatchError,
    ParserFailureError,
    PolicyCheckFailedError,
    SchemaUnknownError,
)
from app.services.lineage_service import LineageService
from app.services.replay_service import ReplayVerificationService
from app.services.raw_store import RawArtifact, RawStoreService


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
        lineage_service: LineageService | None = None,
        parser: Callable[[bytes, str], dict[str, Any]] | None = None,
        policy_evaluator: PolicyEvaluator | None = None,
    ) -> None:
        self.raw_store = raw_store or RawStoreService()
        self.canonicalization_service = canonicalization_service or CanonicalizationService()
        self.lineage_service = lineage_service or LineageService()
        self.parser = parser or self._default_parser
        self.policy_evaluator = policy_evaluator or PolicyEvaluator()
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
        ctx = self.lineage_service.enforce_completeness(action="ingest") if self.lineage_service else nullcontext()
        with ctx:
            self.lineage_service.append_event(
                "workflow_run.started",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"canonical_id": canonical_id, "causation_id": causation_id},
            )
            ingest_policy = self.policy_evaluator.evaluate_ingest_access(source_metadata=source_metadata)
            self.lineage_service.append_event(
                "policy.ingest_access.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": ingest_policy.to_dict(), "causation_id": causation_id},
            )
            if not ingest_policy.allowed:
                raise PolicyCheckFailedError(ingest_policy.reason_code.value)

            artifact = self.raw_store.store_raw_bytes(payload, media_type=media_type, source_metadata=source_metadata)
            artifact_ref = RecordReference(record_type=RecordType.SOURCE, record_id=artifact.id)

            stored_payload = self.raw_store.get_payload(artifact)
            observed_hash = hashlib.sha256(stored_payload).hexdigest()
            if observed_hash != artifact.content_hash:
                raise ChecksumMismatchError(f"checksum_mismatch:{artifact.content_hash}:{observed_hash}")

            self.lineage_service.append_event(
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
                self.lineage_service.append_event(
                    "ingest.parser_failed",
                    operation_name="ingest_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"error": str(exc), "causation_id": causation_id},
                    input_refs=[artifact_ref],
                )
                raise ParserFailureError(str(exc)) from exc

            try:
                IngestEnvelopeContract(
                    media_type=media_type,
                    source_metadata=source_metadata,
                    schema_version=schema_version,
                    payload=parsed,
                )
            except ValueError as exc:
                self.lineage_service.append_event(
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
            self.lineage_service.append_event(
                "ingest.received",
                operation_name="ingest_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"schema_version": schema_version, "batch_id": batch_id, "causation_id": causation_id},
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
                self.lineage_service.append_event(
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
            self.lineage_service.append_event(
                "canonical_record.created",
                operation_name=canonical_record.operation_name,
                operation_version=canonical_record.operation_version,
                workflow_run_id=workflow_run_id,
                metadata={"transform_metadata": canonical_record.metadata, "causation_id": causation_id},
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
            self.lineage_service.append_event(
                "canonical_record.replay_verified",
                operation_name="replay_verification",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={**canonical_record.metadata["replay_verification"], "causation_id": causation_id},
                input_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
                output_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=canonical_record.id)],
            )

            self.lineage_service.append_event(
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
