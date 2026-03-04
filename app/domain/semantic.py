from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import Field, model_validator

from app.domain.common import TimestampedModel
from app.domain.enums import RecordType, SemanticState, ValidationOutcome


class SemanticAssertion(TimestampedModel):
    record_type: RecordType = Field(default=RecordType.SEMANTIC)
    canonical_record_ref: UUID
    state: SemanticState = SemanticState.ASSERTED

    # Source-level assertion is preserved across all states.
    asserted_value: dict[str, Any]

    canonicalized_value: dict[str, Any] | None = None
    inferred_value: dict[str, Any] | None = None
    rejected_reason: str | None = None
    validation_outcome: ValidationOutcome = ValidationOutcome.PASS

    @model_validator(mode="after")
    def validate_state_payload(self) -> "SemanticAssertion":
        if self.state == SemanticState.CANONICALIZED and self.canonicalized_value is None:
            raise ValueError("canonicalized_value is required when state=canonicalized")
        if self.state == SemanticState.INFERRED and self.inferred_value is None:
            raise ValueError("inferred_value is required when state=inferred")
        if self.state in {SemanticState.REJECTED, SemanticState.BLOCKED} and not self.rejected_reason:
            raise ValueError("rejected_reason is required when state=rejected/blocked")
        return self
