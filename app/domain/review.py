from __future__ import annotations

from uuid import UUID

from pydantic import Field

from app.domain.common import TimestampedModel
from app.domain.enums import RecordType, ReviewPriority, ReviewStatus


class ReviewTask(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.REVIEW)
    semantic_assertion_ref: UUID
    status: ReviewStatus = ReviewStatus.OPEN
    priority: ReviewPriority = ReviewPriority.MEDIUM
    reason: str
    assignee: str | None = None
    resolution_note: str | None = None
