from __future__ import annotations

from contextlib import nullcontext
from typing import Any

from app.policy import PolicyContext, PolicyEvaluator
from app.policy.evaluator import PolicyDecision
from app.services.interfaces import AuditEventService, LineageContract
from app.services.lineage_service import LineageService


class TrustPlaneGateway:
    """Single trust-plane interface for policy and lineage controls."""

    def __init__(
        self,
        *,
        policy_evaluator: PolicyEvaluator | None = None,
        lineage_service: LineageContract | None = None,
        audit_event_service: AuditEventService | None = None,
    ) -> None:
        self._policy_evaluator = policy_evaluator or PolicyEvaluator()
        resolved_lineage = lineage_service or LineageService()
        self._lineage_service = resolved_lineage
        self._audit_event_service = audit_event_service or resolved_lineage

    @property
    def lineage_service(self) -> LineageContract | None:
        return self._lineage_service

    def enforce_completeness(self, *, action: str):
        if not self._lineage_service:
            return nullcontext()
        return self._lineage_service.enforce_completeness(action=action)

    def append_event(self, event_name: str, **kwargs: Any) -> None:
        if not self._audit_event_service:
            return
        metadata = dict(kwargs.get("metadata") or {})
        workflow_run_id = str(kwargs.get("workflow_run_id") or metadata.get("workflow_run_id") or "")
        tenant_id = str(kwargs.get("tenant_id") or metadata.get("tenant_id") or "default")
        correlation_id = str(kwargs.get("correlation_id") or metadata.get("correlation_id") or workflow_run_id)
        causation_id = str(kwargs.get("causation_id") or metadata.get("causation_id") or f"wf:{workflow_run_id}:{event_name}")
        actor_id = str((kwargs.get("actor") or {}).get("actor_id") if isinstance(kwargs.get("actor"), dict) else metadata.get("actor") or kwargs.get("operation_name") or "system")
        actor_type = str((kwargs.get("actor") or {}).get("actor_type") if isinstance(kwargs.get("actor"), dict) else "service")
        kwargs["metadata"] = metadata
        kwargs["tenant_id"] = tenant_id
        kwargs["correlation_id"] = correlation_id
        kwargs["causation_id"] = causation_id
        kwargs["actor"] = {"actor_id": actor_id, "actor_type": actor_type}
        self._audit_event_service.append_event(event_name, **kwargs)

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
