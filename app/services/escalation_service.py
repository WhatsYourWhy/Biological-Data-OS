from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.enums import ReviewPriority, SemanticState
from app.domain.semantic import SemanticAssertion


@dataclass(frozen=True)
class EscalationTriggerMatch:
    code: str
    reason: str
    evidence: dict[str, Any]


@dataclass(frozen=True)
class EscalationAssessment:
    matches: tuple[EscalationTriggerMatch, ...]

    @property
    def escalated(self) -> bool:
        return bool(self.matches)

    @property
    def reason_codes(self) -> list[str]:
        return [match.code for match in self.matches]

    @property
    def candidate_evidence(self) -> list[dict[str, Any]]:
        return [match.evidence for match in self.matches]

    @property
    def priority(self) -> ReviewPriority:
        if self.matches:
            return ReviewPriority.CRITICAL
        return ReviewPriority.MEDIUM


class EscalationTriggerService:
    def __init__(self, *, low_confidence_threshold: float = 0.85) -> None:
        self.low_confidence_threshold = low_confidence_threshold

    def assess(
        self,
        *,
        assertion: SemanticAssertion,
        canonical_payload: dict[str, Any],
        source_metadata: dict[str, Any],
    ) -> EscalationAssessment:
        matches: list[EscalationTriggerMatch] = []

        if assertion.rejected_reason and assertion.rejected_reason.startswith("ambiguous_mapping:"):
            matches.append(
                EscalationTriggerMatch(
                    code="ambiguous_mapping",
                    reason=assertion.rejected_reason,
                    evidence={"rejected_reason": assertion.rejected_reason},
                )
            )

        join_context = source_metadata.get("join_context", {})
        if source_metadata.get("sensitive_join") or join_context.get("contains_sensitive"):
            matches.append(
                EscalationTriggerMatch(
                    code="sensitive_join",
                    reason="sensitive_join_detected",
                    evidence={"join_context": join_context or {"sensitive_join": True}},
                )
            )

        if assertion.rejected_reason and assertion.rejected_reason.startswith("ontology_conflict:"):
            matches.append(
                EscalationTriggerMatch(
                    code="ontology_conflict",
                    reason=assertion.rejected_reason,
                    evidence={"rejected_reason": assertion.rejected_reason},
                )
            )
        elif canonical_payload.get("ontology_conflict"):
            matches.append(
                EscalationTriggerMatch(
                    code="ontology_conflict",
                    reason="ontology_conflict:payload",
                    evidence={"ontology_conflict": canonical_payload.get("ontology_conflict")},
                )
            )

        if source_metadata.get("submission_impacting") or canonical_payload.get("submission_impacting"):
            matches.append(
                EscalationTriggerMatch(
                    code="submission_impacting_workflow",
                    reason="submission_impacting_workflow",
                    evidence={
                        "source_submission_impacting": bool(source_metadata.get("submission_impacting")),
                        "payload_submission_impacting": bool(canonical_payload.get("submission_impacting")),
                    },
                )
            )

        inferred_confidence = None
        if assertion.state == SemanticState.INFERRED and assertion.inferred_value is not None:
            inferred_confidence = assertion.inferred_value.get("confidence")
        if isinstance(inferred_confidence, (int, float)) and inferred_confidence < self.low_confidence_threshold:
            matches.append(
                EscalationTriggerMatch(
                    code="low_confidence_inference",
                    reason="low_confidence_inference",
                    evidence={
                        "confidence": float(inferred_confidence),
                        "minimum_required": self.low_confidence_threshold,
                    },
                )
            )

        return EscalationAssessment(matches=tuple(matches))
