from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import ReviewPriority, ReviewStatus
from app.domain.review import ReviewTask
from app.policy import PolicyEvaluator
from app.services.contracts import ReviewTaskContract
from app.services.errors import PolicyCheckFailedError
from app.services.lineage_service import LineageService


@dataclass(frozen=True)
class ReviewDecision:
    task_id: UUID
    decision: str
    actor: str
    note: str | None


class ReviewService:
    def __init__(self, lineage_service: LineageService | None = None, policy_evaluator: PolicyEvaluator | None = None) -> None:
        self.lineage_service = lineage_service
        self.policy_evaluator = policy_evaluator or PolicyEvaluator()
        self._tasks: dict[UUID, ReviewTask] = {}
        self._decisions: dict[UUID, ReviewDecision] = {}

    def open_task(
        self,
        *,
        semantic_assertion_ref: UUID,
        reason: str,
        priority: ReviewPriority = ReviewPriority.MEDIUM,
        assignee: str | None = None,
        workflow_run_id: str = "manual",
    ) -> ReviewTask:
        ReviewTaskContract(semantic_assertion_ref=semantic_assertion_ref, reason=reason, priority=priority)
        ctx = self.lineage_service.enforce_completeness(action="review.open_task") if self.lineage_service else nullcontext()
        with ctx:
            task = ReviewTask(
                semantic_assertion_ref=semantic_assertion_ref,
                reason=reason,
                priority=priority,
                assignee=assignee,
                status=ReviewStatus.OPEN,
            )
            self._tasks[task.id] = task
            if self.lineage_service:
                self.lineage_service.append_event(
                    "review_task.opened",
                    operation_name="review_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"reason": reason, "priority": priority.value},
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
        completeness_action = "review.reject_task" if decision == "rejected" else "review.resolve_task"
        ctx = self.lineage_service.enforce_completeness(action=completeness_action) if self.lineage_service else nullcontext()
        with ctx:
            policy_decision = self.policy_evaluator.evaluate_review_resolution(actor=actor, decision=decision)
            if self.lineage_service:
                self.lineage_service.append_event(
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
            if self.lineage_service:
                self.lineage_service.append_event(
                    "review_task.resolved",
                    operation_name="review_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"decision": decision, "actor": actor},
                )
                semantic_event = "semantic_assertion.reprocessed" if decision == "reprocess" else f"semantic_assertion.{decision}"
                self.lineage_service.append_event(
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
