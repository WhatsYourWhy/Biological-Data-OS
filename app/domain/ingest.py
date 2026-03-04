from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import Field

from app.domain.common import TimestampedModel
from app.domain.enums import RecordType, ValidationOutcome


class IngestRecord(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.INGEST)
    source_record_ref: UUID
    normalized_payload: dict[str, Any]
    ingestion_batch_id: str
    schema_version: str = "v1"
    validation_outcome: ValidationOutcome = ValidationOutcome.PASS
