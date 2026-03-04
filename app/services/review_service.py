from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import ReviewPriority, ReviewStatus
from app.domain.review import ReviewTask
from app.services.contracts import ReviewTaskContract
from app.services.errors import PolicyCheckFailedError
from app.services.lineage_service import LineageService
from app.services.validation_pipeline import ValidationPipeline
from app.services.observability_service import ObservabilityService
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
    ) -> None:
        self.trust_plane = trust_plane or TrustPlaneGateway(
            lineage_service=lineage_service,
            policy_evaluator=policy_evaluator,
        )
        self.lineage_service = self.trust_plane.lineage_service
        self.validation_pipeline = validation_pipeline or ValidationPipeline()
        self.observability_service = observability_service or ObservabilityService()
        self._tasks: dict[UUID, ReviewTask] = {}
        self._decisions: dict[UUID, ReviewDecision] = {}
        self._workflow_total = 0
        self._workflow_escalated = 0
        self._decision_outcomes: dict[str, int] = {"approved": 0, "rejected": 0}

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
            self._tasks[task.id] = task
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
    ) -> ReviewTask:
        if decision == "rejected":
            completeness_action = "review.reject_task"
        elif decision == "approved":
            completeness_action = "review.approve_task"
        else:
            completeness_action = "review.resolve_task"
        with self.trust_plane.enforce_completeness(action=completeness_action):
            policy_decision = self.trust_plane.evaluate_review_resolution(actor=actor, decision=decision)
            self.trust_plane.append_event(
                "policy.review_resolution.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"task_id": str(task_id), "decision": policy_decision.to_dict()},
            )
            if not policy_decision.allowed:
                raise PolicyCheckFailedError(policy_decision.reason_code.value)

            task = self._tasks[task_id]
            resolved = task.model_copy(update={"status": ReviewStatus.RESOLVED, "resolution_note": note})
            self._tasks[task_id] = resolved
            self._decisions[task_id] = ReviewDecision(task_id=task_id, decision=decision, actor=actor, note=note)
            if decision in self._decision_outcomes:
                self._decision_outcomes[decision] += 1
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
        tasks = list(self._tasks.values())
        if status is None:
            return tasks
        return [task for task in tasks if task.status == status]

    def get_decision(self, task_id: UUID) -> ReviewDecision | None:
        return self._decisions.get(task_id)

    def track_workflow_escalation(self, *, escalated: bool) -> None:
        self._workflow_total += 1
        if escalated:
            self._workflow_escalated += 1

    def observability_metrics(self) -> dict[str, float | int]:
        escalation_rate = (self._workflow_escalated / self._workflow_total) if self._workflow_total else 0.0
        return {
            "workflow_total": self._workflow_total,
            "workflow_escalated": self._workflow_escalated,
            "escalation_rate": escalation_rate,
            "approved_outcomes": self._decision_outcomes["approved"],
            "rejected_outcomes": self._decision_outcomes["rejected"],
        }
