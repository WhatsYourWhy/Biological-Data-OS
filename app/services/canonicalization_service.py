from __future__ import annotations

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


class CanonicalizationService:
    def __init__(self, rule_engine: RuleEngine | None = None) -> None:
        self.rule_engine = rule_engine or RuleEngine(
            rules=[
                RuleSpec("normalize_aliases", "1.0.0", normalize_aliases),
                RuleSpec("normalize_units", "1.0.0", normalize_units),
                RuleSpec("apply_canonical_forms", "1.0.0", apply_canonical_forms),
                RuleSpec("apply_validations", "1.0.0", apply_validations),
            ]
        )

    def canonicalize(
        self,
        ingest_record: IngestRecord,
        *,
        canonical_id: str,
        workflow_run_id: str,
    ) -> CanonicalRecord:
        result = self.rule_engine.run(ingest_record.normalized_payload)

        return CanonicalRecord(
            canonical_id=canonical_id,
            ingest_record_ref=ingest_record.id,
            canonical_payload=result.payload,
            operation_name="canonicalization",
            operation_version="1.0.0",
            workflow_run_id=workflow_run_id,
            metadata={
                "schema_version": ingest_record.schema_version,
                "rule_execution": [entry.__dict__ for entry in result.executed_rules],
            },
        )

    @staticmethod
    def ingest_from_payload(
        payload: dict[str, Any],
        *,
        source_record_ref: UUID,
        batch_id: str,
        schema_version: str = "v1",
    ) -> IngestRecord:
        return IngestRecord(
            source_record_ref=source_record_ref,
            normalized_payload=dict(payload),
            ingestion_batch_id=batch_id,
            schema_version=schema_version,
        )
