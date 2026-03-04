from __future__ import annotations

from contextlib import nullcontext
from typing import Any

from app.policy import PolicyContext, PolicyEvaluator
from app.policy.evaluator import PolicyDecision
from app.services.lineage_service import LineageService


class TrustPlaneGateway:
    """Single trust-plane interface for policy and lineage controls."""

    def __init__(
        self,
        *,
        policy_evaluator: PolicyEvaluator | None = None,
        lineage_service: LineageService | None = None,
    ) -> None:
        self._policy_evaluator = policy_evaluator or PolicyEvaluator()
        self._lineage_service = lineage_service or LineageService()

    @property
    def lineage_service(self) -> LineageService | None:
        return self._lineage_service

    def enforce_completeness(self, *, action: str):
        if not self._lineage_service:
            return nullcontext()
        return self._lineage_service.enforce_completeness(action=action)

    def append_event(self, event_name: str, **kwargs: Any) -> None:
        if not self._lineage_service:
            return
        metadata = dict(kwargs.get("metadata") or {})
        if kwargs.get("workflow_run_id") and "causation_id" not in metadata:
            metadata["causation_id"] = f"wf:{kwargs['workflow_run_id']}:{event_name}"
        kwargs["metadata"] = metadata
        self._lineage_service.append_event(event_name, **kwargs)

    def evaluate_ingest_access(self, *, source_metadata: dict[str, Any], context: PolicyContext | None = None) -> PolicyDecision:
        return self._policy_evaluator.evaluate_ingest_access(source_metadata=source_metadata, context=context)

    def evaluate_canonical_promotion(self, **kwargs: Any) -> PolicyDecision:
        return self._policy_evaluator.evaluate_canonical_promotion(**kwargs)

    def evaluate_semantic_resolution(self, *, confidence: float, context: PolicyContext | None = None) -> PolicyDecision:
        return self._policy_evaluator.evaluate_semantic_resolution(confidence=confidence, context=context)

    def evaluate_retrieval_access(self, *, context: PolicyContext, resource_tenant_id: str) -> PolicyDecision:
        return self._policy_evaluator.evaluate_retrieval_access(context=context, resource_tenant_id=resource_tenant_id)

    def evaluate_workflow_mount(self, *, context: PolicyContext) -> PolicyDecision:
        return self._policy_evaluator.evaluate_workflow_mount(context=context)

    def evaluate_review_resolution(self, *, actor: str, decision: str, context: PolicyContext | None = None) -> PolicyDecision:
        return self._policy_evaluator.evaluate_review_resolution(actor=actor, decision=decision, context=context)
