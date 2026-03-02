from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class PolicyReasonCode(StrEnum):
    ALLOWED = "allowed"
    INGEST_ACCESS_DENIED = "ingest_access_denied"
    CONFIDENCE_BELOW_THRESHOLD = "confidence_below_threshold"
    REGULATED_OUTPUT_RESTRICTED = "regulated_output_restricted"
    REVIEW_ACTOR_UNAUTHORIZED = "review_actor_unauthorized"
    REVIEW_DECISION_INVALID = "review_decision_invalid"


@dataclass(frozen=True)
class PolicyDecision:
    check_point: str
    allowed: bool
    reason_code: PolicyReasonCode
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["reason_code"] = self.reason_code.value
        return payload


class PolicyEvaluator:
    def __init__(
        self,
        *,
        minimum_confidence: float = 0.8,
        regulated_fields: set[str] | None = None,
        allowed_review_decisions: set[str] | None = None,
    ) -> None:
        self.minimum_confidence = minimum_confidence
        self.regulated_fields = regulated_fields or {"ssn", "national_id"}
        self.allowed_review_decisions = allowed_review_decisions or {"approved", "rejected", "escalated"}

    def evaluate_ingest_access(self, *, source_metadata: dict[str, Any]) -> PolicyDecision:
        denied = bool(source_metadata.get("access_denied", False))
        if denied:
            return PolicyDecision(
                check_point="ingest.access",
                allowed=False,
                reason_code=PolicyReasonCode.INGEST_ACCESS_DENIED,
                details={"source": source_metadata.get("source")},
            )
        return PolicyDecision(
            check_point="ingest.access",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"source": source_metadata.get("source")},
        )

    def evaluate_canonical_promotion(
        self,
        *,
        canonical_payload: dict[str, Any],
        confidence: float,
        allow_regulated_output: bool = False,
    ) -> PolicyDecision:
        if confidence < self.minimum_confidence:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.CONFIDENCE_BELOW_THRESHOLD,
                details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
            )

        regulated_hits = sorted(set(canonical_payload).intersection(self.regulated_fields))
        if regulated_hits and not allow_regulated_output:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.REGULATED_OUTPUT_RESTRICTED,
                details={"regulated_fields": regulated_hits},
            )

        return PolicyDecision(
            check_point="canonicalization.promotion",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
        )

    def evaluate_semantic_resolution(self, *, confidence: float) -> PolicyDecision:
        if confidence < self.minimum_confidence:
            return PolicyDecision(
                check_point="semantic_resolution.confidence",
                allowed=False,
                reason_code=PolicyReasonCode.CONFIDENCE_BELOW_THRESHOLD,
                details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
            )
        return PolicyDecision(
            check_point="semantic_resolution.confidence",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
        )

    def evaluate_review_resolution(self, *, actor: str, decision: str) -> PolicyDecision:
        if not actor.startswith("reviewer:"):
            return PolicyDecision(
                check_point="review.resolution",
                allowed=False,
                reason_code=PolicyReasonCode.REVIEW_ACTOR_UNAUTHORIZED,
                details={"actor": actor},
            )
        if decision not in self.allowed_review_decisions:
            return PolicyDecision(
                check_point="review.resolution",
                allowed=False,
                reason_code=PolicyReasonCode.REVIEW_DECISION_INVALID,
                details={"decision": decision, "allowed_decisions": sorted(self.allowed_review_decisions)},
            )
        return PolicyDecision(
            check_point="review.resolution",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"actor": actor, "decision": decision},
        )
