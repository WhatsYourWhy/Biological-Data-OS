from __future__ import annotations

from uuid import UUID
from typing import Any

from pydantic import Field

from app.domain.common import TimestampedModel
from app.domain.enums import RecordType, ReviewPriority, ReviewStatus, ValidationOutcome


class ReviewTask(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.REVIEW)
    semantic_assertion_ref: UUID
    status: ReviewStatus = ReviewStatus.OPEN
    priority: ReviewPriority = ReviewPriority.MEDIUM
    reason: str
    reason_codes: list[str] = Field(default_factory=list)
    candidate_evidence: list[dict[str, Any]] = Field(default_factory=list)
    assignee: str | None = None
    resolution_note: str | None = None
    validation_outcome: ValidationOutcome = ValidationOutcome.REVIEW_REQUIRED
