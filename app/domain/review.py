from __future__ import annotations

from uuid import UUID
from typing import Any

from pydantic import Field

from app.domain.common import TimestampedModel
from app.domain.enums import (
    RecordType,
    ReviewClass,
    ReviewPriority,
    ReviewStatus,
    ReviewType,
    ValidationOutcome,
)


class ReviewTask(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.REVIEW)
    semantic_assertion_ref: UUID
    review_class: ReviewClass = ReviewClass.GOVERNANCE
    review_type: ReviewType = ReviewType.SEMANTIC_MAPPING
    subject_ref: str | None = None
    status: ReviewStatus = ReviewStatus.OPEN
    priority: ReviewPriority = ReviewPriority.MEDIUM
    reason: str
    reason_codes: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    candidate_evidence: list[dict[str, Any]] = Field(default_factory=list)
    assignee: str | None = None
    resolution_note: str | None = None
    resolution_code: str | None = None
    resolution_evidence_refs: list[str] = Field(default_factory=list)
    affects_canonical_version_refs: list[str] = Field(default_factory=list)
    affects_semantic_version_refs: list[str] = Field(default_factory=list)
    affects_lineage_event_refs: list[str] = Field(default_factory=list)
    validation_outcome: ValidationOutcome = ValidationOutcome.REVIEW_REQUIRED
