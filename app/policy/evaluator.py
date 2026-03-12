from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4
from typing import Any


class PolicyReasonCode(StrEnum):
    ALLOWED = "allowed"
    INGEST_ACCESS_DENIED = "ingest_access_denied"
    TENANT_MISMATCH = "tenant_mismatch"
    DATA_TIER_NOT_ALLOWED = "data_tier_not_allowed"
    CONTEXT_OF_USE_DENIED = "context_of_use_denied"
    CONFIDENCE_BELOW_THRESHOLD = "confidence_below_threshold"
    REGULATED_OUTPUT_RESTRICTED = "regulated_output_restricted"
    REVIEW_ACTOR_UNAUTHORIZED = "review_actor_unauthorized"
    REVIEW_DECISION_INVALID = "review_decision_invalid"
    GOVERNED_REVIEW_REQUIRED = "governed_review_required"
    REVIEW_RECORD_REQUIRED = "review_record_required"


@dataclass(frozen=True)
class PolicyContext:
    tenant_id: str
    data_policy_tier: str
    context_of_use: str
    actor_id: str | None = None


@dataclass(frozen=True)
class PolicyDecisionProvenance:
    decision_id: str
    evaluated_at: str
    policy_version: str
    inputs: dict[str, Any]


@dataclass(frozen=True)
class PolicyDecision:
    check_point: str
    allowed: bool
    reason_code: PolicyReasonCode
    details: dict[str, Any]
    provenance: PolicyDecisionProvenance

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["reason_code"] = self.reason_code.value
        return payload


class PolicyEvaluator:
    def __init__(
        self,
        *,
        minimum_confidence: float = 0.8,
        policy_version: str = "trust-policy.v2",
        regulated_fields: set[str] | None = None,
        allowed_review_decisions: set[str] | None = None,
        allowed_contexts_by_tier: dict[str, set[str]] | None = None,
    ) -> None:
        self.minimum_confidence = minimum_confidence
        self.policy_version = policy_version
        self.regulated_fields = regulated_fields or {"ssn", "national_id"}
        self.allowed_review_decisions = allowed_review_decisions or {"approved", "rejected", "escalated"}
        self.allowed_contexts_by_tier = allowed_contexts_by_tier or {
            "public": {"ingest", "retrieval", "workflow_mount", "review_resolution"},
            "controlled": {"ingest", "retrieval", "workflow_mount", "review_resolution"},
            "phi": {"ingest", "workflow_mount", "review_resolution"},
        }

    def _build_provenance(self, *, check_point: str, inputs: dict[str, Any]) -> PolicyDecisionProvenance:
        return PolicyDecisionProvenance(
            decision_id=str(uuid4()),
            evaluated_at=datetime.now(UTC).isoformat(),
            policy_version=self.policy_version,
            inputs={"check_point": check_point, **inputs},
        )

    def _evaluate_context(self, *, check_point: str, context: PolicyContext) -> PolicyDecision | None:
        tier = context.data_policy_tier.strip().lower()
        allowed_contexts = self.allowed_contexts_by_tier.get(tier, {"ingest", "retrieval"})
        if context.context_of_use not in allowed_contexts:
            return PolicyDecision(
                check_point=check_point,
                allowed=False,
                reason_code=PolicyReasonCode.CONTEXT_OF_USE_DENIED,
                details={
                    "data_policy_tier": tier,
                    "context_of_use": context.context_of_use,
                    "allowed_contexts": sorted(allowed_contexts),
                },
                provenance=self._build_provenance(check_point=check_point, inputs={"context": asdict(context)}),
            )
        return None

    def evaluate_ingest_access(self, *, source_metadata: dict[str, Any], context: PolicyContext | None = None) -> PolicyDecision:
        actor_tenant_id = str(source_metadata.get("actor_tenant_id", source_metadata.get("tenant_id", "default")))
        policy_context = context or PolicyContext(
            tenant_id=actor_tenant_id,
            data_policy_tier=str(source_metadata.get("data_policy_tier", "public")),
            context_of_use="ingest",
            actor_id=source_metadata.get("actor"),
        )
        context_decision = self._evaluate_context(check_point="ingest.access", context=policy_context)
        if context_decision is not None:
            return context_decision

        source_tenant_id = str(source_metadata.get("tenant_id", policy_context.tenant_id))
        if source_tenant_id != policy_context.tenant_id:
            return PolicyDecision(
                check_point="ingest.access",
                allowed=False,
                reason_code=PolicyReasonCode.TENANT_MISMATCH,
                details={"tenant_id": policy_context.tenant_id, "source_tenant_id": source_tenant_id},
                provenance=self._build_provenance(
                    check_point="ingest.access",
                    inputs={"context": asdict(policy_context), "source_tenant_id": source_tenant_id},
                ),
            )

        denied = bool(source_metadata.get("access_denied", False))
        if denied:
            return PolicyDecision(
                check_point="ingest.access",
                allowed=False,
                reason_code=PolicyReasonCode.INGEST_ACCESS_DENIED,
                details={"source": source_metadata.get("source")},
                provenance=self._build_provenance(
                    check_point="ingest.access",
                    inputs={"context": asdict(policy_context), "source_metadata": source_metadata},
                ),
            )
        return PolicyDecision(
            check_point="ingest.access",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"source": source_metadata.get("source")},
            provenance=self._build_provenance(
                check_point="ingest.access",
                inputs={"context": asdict(policy_context), "source_metadata": source_metadata},
            ),
        )

    def evaluate_canonical_promotion(
        self,
        *,
        canonical_payload: dict[str, Any],
        confidence: float,
        allow_regulated_output: bool = False,
        requires_governed_review: bool = False,
        governed_review_completed: bool = False,
        requires_review_record: bool = False,
        review_record_completed: bool = False,
        context: PolicyContext | None = None,
    ) -> PolicyDecision:
        policy_context = context or PolicyContext(
            tenant_id=str(canonical_payload.get("tenant_id", "default")),
            data_policy_tier=str(canonical_payload.get("data_policy_tier", "controlled")),
            context_of_use="ingest",
        )
        context_decision = self._evaluate_context(check_point="canonicalization.promotion", context=policy_context)
        if context_decision is not None:
            return context_decision
        if requires_review_record and not review_record_completed:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.REVIEW_RECORD_REQUIRED,
                details={
                    "requires_review_record": requires_review_record,
                    "review_record_completed": review_record_completed,
                },
                provenance=self._build_provenance(
                    check_point="canonicalization.promotion",
                    inputs={
                        "context": asdict(policy_context),
                        "requires_review_record": requires_review_record,
                        "review_record_completed": review_record_completed,
                    },
                ),
            )

        if requires_governed_review and not governed_review_completed:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.GOVERNED_REVIEW_REQUIRED,
                details={
                    "requires_governed_review": requires_governed_review,
                    "governed_review_completed": governed_review_completed,
                },
                provenance=self._build_provenance(
                    check_point="canonicalization.promotion",
                    inputs={
                        "context": asdict(policy_context),
                        "requires_governed_review": requires_governed_review,
                        "governed_review_completed": governed_review_completed,
                    },
                ),
            )

        if confidence < self.minimum_confidence:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.CONFIDENCE_BELOW_THRESHOLD,
                details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
                provenance=self._build_provenance(
                    check_point="canonicalization.promotion",
                    inputs={"context": asdict(policy_context), "confidence": confidence},
                ),
            )

        regulated_hits = sorted(set(canonical_payload).intersection(self.regulated_fields))
        if regulated_hits and not allow_regulated_output:
            return PolicyDecision(
                check_point="canonicalization.promotion",
                allowed=False,
                reason_code=PolicyReasonCode.REGULATED_OUTPUT_RESTRICTED,
                details={"regulated_fields": regulated_hits},
                provenance=self._build_provenance(
                    check_point="canonicalization.promotion",
                    inputs={"context": asdict(policy_context), "regulated_fields": regulated_hits},
                ),
            )

        return PolicyDecision(
            check_point="canonicalization.promotion",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
            provenance=self._build_provenance(
                check_point="canonicalization.promotion",
                inputs={"context": asdict(policy_context), "confidence": confidence},
            ),
        )

    def evaluate_semantic_resolution(self, *, confidence: float, context: PolicyContext | None = None) -> PolicyDecision:
        policy_context = context or PolicyContext(
            tenant_id="default",
            data_policy_tier="controlled",
            context_of_use="workflow_mount",
        )
        context_decision = self._evaluate_context(check_point="semantic_resolution.confidence", context=policy_context)
        if context_decision is not None:
            return context_decision

        if confidence < self.minimum_confidence:
            return PolicyDecision(
                check_point="semantic_resolution.confidence",
                allowed=False,
                reason_code=PolicyReasonCode.CONFIDENCE_BELOW_THRESHOLD,
                details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
                provenance=self._build_provenance(
                    check_point="semantic_resolution.confidence",
                    inputs={"context": asdict(policy_context), "confidence": confidence},
                ),
            )
        return PolicyDecision(
            check_point="semantic_resolution.confidence",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"confidence": confidence, "minimum_confidence": self.minimum_confidence},
            provenance=self._build_provenance(
                check_point="semantic_resolution.confidence",
                inputs={"context": asdict(policy_context), "confidence": confidence},
            ),
        )

    def evaluate_retrieval_access(self, *, context: PolicyContext, resource_tenant_id: str) -> PolicyDecision:
        context_decision = self._evaluate_context(check_point="retrieval.access", context=context)
        if context_decision is not None:
            return context_decision
        if resource_tenant_id != context.tenant_id:
            return PolicyDecision(
                check_point="retrieval.access",
                allowed=False,
                reason_code=PolicyReasonCode.TENANT_MISMATCH,
                details={"tenant_id": context.tenant_id, "resource_tenant_id": resource_tenant_id},
                provenance=self._build_provenance(
                    check_point="retrieval.access",
                    inputs={"context": asdict(context), "resource_tenant_id": resource_tenant_id},
                ),
            )
        return PolicyDecision(
            check_point="retrieval.access",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"tenant_id": context.tenant_id, "resource_tenant_id": resource_tenant_id},
            provenance=self._build_provenance(
                check_point="retrieval.access",
                inputs={"context": asdict(context), "resource_tenant_id": resource_tenant_id},
            ),
        )

    def evaluate_workflow_mount(self, *, context: PolicyContext) -> PolicyDecision:
        context_decision = self._evaluate_context(check_point="workflow.mount", context=context)
        if context_decision is not None:
            return context_decision
        return PolicyDecision(
            check_point="workflow.mount",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"tenant_id": context.tenant_id, "context_of_use": context.context_of_use},
            provenance=self._build_provenance(check_point="workflow.mount", inputs={"context": asdict(context)}),
        )

    def evaluate_review_resolution(self, *, actor: str, decision: str, context: PolicyContext | None = None) -> PolicyDecision:
        policy_context = context or PolicyContext(
            tenant_id="default",
            data_policy_tier="controlled",
            context_of_use="review_resolution",
            actor_id=actor,
        )
        context_decision = self._evaluate_context(check_point="review.resolution", context=policy_context)
        if context_decision is not None:
            return context_decision
        if not actor.startswith("reviewer:"):
            return PolicyDecision(
                check_point="review.resolution",
                allowed=False,
                reason_code=PolicyReasonCode.REVIEW_ACTOR_UNAUTHORIZED,
                details={"actor": actor},
                provenance=self._build_provenance(
                    check_point="review.resolution",
                    inputs={"context": asdict(policy_context), "actor": actor, "decision": decision},
                ),
            )
        if decision not in self.allowed_review_decisions:
            return PolicyDecision(
                check_point="review.resolution",
                allowed=False,
                reason_code=PolicyReasonCode.REVIEW_DECISION_INVALID,
                details={"decision": decision, "allowed_decisions": sorted(self.allowed_review_decisions)},
                provenance=self._build_provenance(
                    check_point="review.resolution",
                    inputs={"context": asdict(policy_context), "actor": actor, "decision": decision},
                ),
            )
        return PolicyDecision(
            check_point="review.resolution",
            allowed=True,
            reason_code=PolicyReasonCode.ALLOWED,
            details={"actor": actor, "decision": decision},
            provenance=self._build_provenance(
                check_point="review.resolution",
                inputs={"context": asdict(policy_context), "actor": actor, "decision": decision},
            ),
        )
