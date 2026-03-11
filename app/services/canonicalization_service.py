from __future__ import annotations

import hashlib
import json
import platform
import sys
from typing import Any
from uuid import UUID

from app.domain.canonical import CanonicalRecord
from app.domain.ingest import IngestRecord
from app.rules import (
    RuleEngine,
    RuleSpec,
    apply_canonical_forms,
    apply_validations,
    normalize_aliases,
    normalize_units,
)
from app.services.errors import CanonicalPromotionBlockedError
from app.services.validation_pipeline import ValidationPipeline
from app.services.schema_registry import validate_runtime_contract
from app.policy import PolicyContext
from app.trust_plane import TrustPlaneGateway


class CanonicalizationService:
    def __init__(
        self,
        rule_engine: RuleEngine | None = None,
        policy_evaluator=None,
        trust_plane: TrustPlaneGateway | None = None,
        validation_pipeline: ValidationPipeline | None = None,
    ) -> None:
        self.rule_engine = rule_engine or RuleEngine(
            rules=[
                RuleSpec("normalize_aliases", "1.0.0", normalize_aliases),
                RuleSpec("normalize_units", "1.0.0", normalize_units),
                RuleSpec("apply_canonical_forms", "1.0.0", apply_canonical_forms),
                RuleSpec("apply_validations", "1.0.0", apply_validations),
            ]
        )
        self.trust_plane = trust_plane or TrustPlaneGateway(policy_evaluator=policy_evaluator)
        self.validation_pipeline = validation_pipeline or ValidationPipeline()
        self._transform_fingerprint = self._build_transform_fingerprint()

    def canonicalize(
        self,
        ingest_record: IngestRecord,
        *,
        canonical_id: str,
        workflow_run_id: str,
        input_artifact_hash: str = "unknown",
    ) -> CanonicalRecord:
        result = self.rule_engine.run(ingest_record.normalized_payload)
        canonical_validation = self.validation_pipeline.validate_canonical_validity(canonical_payload=result.payload)
        policy_decision = self.trust_plane.evaluate_canonical_promotion(
            canonical_payload=result.payload,
            confidence=1.0,
            allow_regulated_output=bool(result.payload.get("allow_regulated_output", False)),
            context=PolicyContext(
                tenant_id=str(result.payload.get("tenant_id", ingest_record.normalized_payload.get("tenant_id", "default"))),
                data_policy_tier=str(result.payload.get("data_policy_tier", ingest_record.normalized_payload.get("data_policy_tier", "controlled"))),
                context_of_use="ingest",
            ),
        )
        workflow_validation = self.validation_pipeline.validate_workflow_fitness(policy_allowed=policy_decision.allowed)
        if not policy_decision.allowed:
            raise CanonicalPromotionBlockedError(policy_decision.reason_code.value)

        validate_runtime_contract(
            "canonical-envelope",
            {
                "canonical_id": canonical_id,
                "ingest_record_ref": str(ingest_record.id),
                "canonical_payload": result.payload,
            },
        )
        return CanonicalRecord(
            canonical_id=canonical_id,
            ingest_record_ref=ingest_record.id,
            canonical_payload=result.payload,
            operation_name="canonicalization",
            operation_version="1.0.0",
            workflow_run_id=workflow_run_id,
            metadata={
                "schema_version": ingest_record.schema_version,
                "input_artifact_hash": input_artifact_hash,
                "transform_function_id": "canonicalization.rule_engine.run",
                "transform_version": self._transform_fingerprint,
                "validation_outcome": canonical_validation.outcome.value,
                "validation_stages": [canonical_validation.as_dict(), workflow_validation.as_dict()],
                "policy_decisions": [policy_decision.to_dict()],
                "runtime_context": self._runtime_context(),
                "rule_execution": [entry.__dict__ for entry in result.executed_rules],
            },
        )

    def _build_transform_fingerprint(self) -> str:
        payload = [
            {"name": rule.name, "version": rule.version}
            for rule in self.rule_engine.rules
        ]
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _runtime_context() -> dict[str, str]:
        return {
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
        }

    @staticmethod
    def ingest_from_payload(
        payload: dict[str, Any],
        *,
        source_record_ref: UUID,
        batch_id: str,
        schema_version: str = "v1",
    ) -> IngestRecord:
        validate_runtime_contract(
            "domain-payload-ingest-envelope",
            {
                "media_type": "application/json",
                "source_metadata": {},
                "schema_version": schema_version,
                "payload": payload,
            },
        )
        return IngestRecord(
            source_record_ref=source_record_ref,
            normalized_payload=dict(payload),
            ingestion_batch_id=batch_id,
            schema_version=schema_version,
        )
