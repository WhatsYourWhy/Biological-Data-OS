from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import RecordType


class TimestampedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_timestamp_order(self) -> "TimestampedModel":
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at")
        return self


class OperationProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_name: str
    operation_version: str
    workflow_run_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecordReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_type: RecordType
    record_id: UUID
