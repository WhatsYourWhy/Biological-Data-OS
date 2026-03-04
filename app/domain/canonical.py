from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import Field

from app.domain.common import OperationProvenance, RecordReference, TimestampedModel
from app.domain.enums import RecordType, ValidationOutcome


class CanonicalRecord(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.CANONICAL)
    canonical_id: str
    ingest_record_ref: UUID
    canonical_payload: dict[str, Any]

    operation_name: str
    operation_version: str
    workflow_run_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    validation_outcome: ValidationOutcome = ValidationOutcome.PASS
    input_refs: list[RecordReference] = Field(default_factory=list)
    output_refs: list[RecordReference] = Field(default_factory=list)

    provenance: OperationProvenance | None = None

    def model_post_init(self, __context: Any) -> None:
        if self.provenance is None:
            self.provenance = OperationProvenance(
                operation_name=self.operation_name,
                operation_version=self.operation_version,
                workflow_run_id=self.workflow_run_id,
                metadata=self.metadata,
            )
