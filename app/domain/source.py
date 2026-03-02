from __future__ import annotations

from typing import Any

from pydantic import Field

from app.domain.common import TimestampedModel
from app.domain.enums import RecordType


class SourceRecord(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.SOURCE)
    source_system: str
    source_record_id: str
    schema_version: str = "v1"
    payload: dict[str, Any]
