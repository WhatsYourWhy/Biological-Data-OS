from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import ReviewPriority, ReviewStatus
from app.domain.review import ReviewTask
from app.persistence.repositories.runtime_state_repository import (
    InMemoryReviewRuntimeRepository,
    ReviewDecisionRecord,
    ReviewRuntimeRepository,
)
from app.services.contracts import ReviewTaskContract
from app.services.errors import PolicyCheckFailedError
from app.services.lineage_service import LineageService
from app.services.validation_pipeline import ValidationPipeline
from app.services.observability_service import ObservabilityService
from app.policy import PolicyContext
from app.trust_plane import TrustPlaneGateway


@dataclass(frozen=True)
class ReviewDecision:
    task_id: UUID
    decision: str
    actor: str
    note: str | None


class ReviewService:
    def __init__(
        self,
        lineage_service: LineageService | None = None,
        policy_evaluator=None,
        trust_plane: TrustPlaneGateway | None = None,
        validation_pipeline: ValidationPipeline | None = None,
        observability_service: ObservabilityService | None = None,
        runtime_repository: ReviewRuntimeRepository | None = None,
    ) -> None:
        self.trust_plane = trust_plane or TrustPlaneGateway(
            lineage_service=lineage_service,
            policy_evaluator=policy_evaluator,
        )
        self.lineage_service = self.trust_plane.lineage_service
        self.validation_pipeline = validation_pipeline or ValidationPipeline()
        self.observability_service = observability_service or ObservabilityService()
        self.runtime_repository = runtime_repository or InMemoryReviewRuntimeRepository()

    def open_task(
        self,
        *,
        semantic_assertion_ref: UUID,
        reason: str,
        priority: ReviewPriority = ReviewPriority.MEDIUM,
        assignee: str | None = None,
        reason_codes: list[str] | None = None,
        candidate_evidence: list[dict] | None = None,
        workflow_run_id: str = "manual",
        tenant_id: str = "default",
        data_policy_tier: str = "controlled",
    ) -> ReviewTask:
        ReviewTaskContract(semantic_assertion_ref=semantic_assertion_ref, reason=reason, priority=priority)
        with self.trust_plane.enforce_completeness(action="review.open_task"):
            task = ReviewTask(
                semantic_assertion_ref=semantic_assertion_ref,
                reason=reason,
                reason_codes=reason_codes or [],
                candidate_evidence=candidate_evidence or [],
                priority=priority,
                assignee=assignee,
                status=ReviewStatus.OPEN,
            )
            self.runtime_repository.save_task(task)
            review_validation = self.validation_pipeline.validate_semantic_resolvability(analyte="review", candidate_count=2)
            self.trust_plane.append_event(
                "review_task.opened",
                operation_name="review_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={
                    "reason": reason,
                    "reason_codes": reason_codes or [],
                    "candidate_evidence": candidate_evidence or [],
                    "priority": priority.value,
                    "validation": review_validation.as_dict(),
                },
            )
            return task

    def resolve_task(
        self,
        task_id: UUID,
        *,
        actor: str,
        decision: str,
        note: str | None = None,
        workflow_run_id: str = "manual",
        tenant_id: str = "default",
        data_policy_tier: str = "controlled",
    ) -> ReviewTask:
        if decision == "rejected":
            completeness_action = "review.reject_task"
        elif decision == "approved":
            completeness_action = "review.approve_task"
        elif decision == "escalated":
            completeness_action = "review.escalate_task"
        else:
            completeness_action = "review.resolve_task"
        with self.trust_plane.enforce_completeness(action=completeness_action):
            policy_decision = self.trust_plane.evaluate_review_resolution(
                actor=actor,
                decision=decision,
                context=PolicyContext(
                    tenant_id=tenant_id,
                    data_policy_tier=data_policy_tier,
                    context_of_use="review_resolution",
                    actor_id=actor,
                ),
            )
            self.trust_plane.append_event(
                "policy.review_resolution.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"task_id": str(task_id), "decision": policy_decision.to_dict()},
            )
            if not policy_decision.allowed:
                raise PolicyCheckFailedError(policy_decision.reason_code.value)

            task = self.runtime_repository.get_task(task_id)
            if task is None:
                raise KeyError(task_id)
            if task.status is not ReviewStatus.OPEN:
                raise ValueError(f"invalid_review_transition:{task.status.value}->resolved")

            target_status = ReviewStatus.REJECTED if decision == "rejected" else ReviewStatus.RESOLVED
            resolved = task.model_copy(update={"status": target_status, "resolution_note": note})
            self.runtime_repository.save_task(resolved)
            self.runtime_repository.save_decision(
                ReviewDecisionRecord(task_id=task_id, decision=decision, actor=actor, note=note)
            )
            self.runtime_repository.increment_decision_outcome(decision)
            workflow_validation = self.validation_pipeline.validate_workflow_fitness(policy_allowed=policy_decision.allowed)
            self.trust_plane.append_event(
                "review_task.resolved",
                operation_name="review_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": decision, "actor": actor, "validation": workflow_validation.as_dict()},
            )
            semantic_event = "semantic_assertion.reprocessed" if decision == "reprocess" else f"semantic_assertion.{decision}"
            self.trust_plane.append_event(
                semantic_event,
                operation_name="review_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"task_id": str(task_id), "decision": decision},
            )
            return resolved

    def list_tasks(self, *, status: ReviewStatus | None = None) -> list[ReviewTask]:
        tasks = self.runtime_repository.list_tasks()
        if status is None:
            return tasks
        return [task for task in tasks if task.status == status]

    def get_decision(self, task_id: UUID) -> ReviewDecision | None:
        decision = self.runtime_repository.get_decision(task_id)
        if decision is None:
            return None
        return ReviewDecision(**decision.__dict__)

    def track_workflow_escalation(self, *, escalated: bool) -> None:
        self.runtime_repository.record_workflow(escalated=escalated)

    def observability_metrics(self) -> dict[str, float | int]:
        state = self.runtime_repository.get_state()
        escalation_rate = (state.workflow_escalated / state.workflow_total) if state.workflow_total else 0.0
        return {
            "workflow_total": state.workflow_total,
            "workflow_escalated": state.workflow_escalated,
            "escalation_rate": escalation_rate,
            "approved_outcomes": state.approved_outcomes,
            "rejected_outcomes": state.rejected_outcomes,
        }
