from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from uuid import UUID

from app.domain.review import ReviewTask


@dataclass(frozen=True)
class ReviewDecisionRecord:
    task_id: UUID
    decision: str
    actor: str
    note: str | None
    resolution_code: str | None = None
    resolution_evidence_refs: list[str] | None = None
    affects_canonical_version_refs: list[str] | None = None
    affects_semantic_version_refs: list[str] | None = None
    affects_lineage_event_refs: list[str] | None = None


@dataclass(frozen=True)
class ReviewRuntimeState:
    workflow_total: int = 0
    workflow_escalated: int = 0
    approved_outcomes: int = 0
    rejected_outcomes: int = 0


class ReviewRuntimeRepository:
    def save_task(self, task: ReviewTask) -> None: ...

    def get_task(self, task_id: UUID) -> ReviewTask | None: ...

    def list_tasks(self) -> list[ReviewTask]: ...

    def save_decision(self, decision: ReviewDecisionRecord) -> None: ...

    def get_decision(self, task_id: UUID) -> ReviewDecisionRecord | None: ...

    def increment_decision_outcome(self, decision: str) -> None: ...

    def record_workflow(self, *, escalated: bool) -> None: ...

    def get_state(self) -> ReviewRuntimeState: ...


class InMemoryReviewRuntimeRepository(ReviewRuntimeRepository):
    def __init__(self) -> None:
        self._lock = Lock()
        self._tasks: dict[UUID, ReviewTask] = {}
        self._decisions: dict[UUID, ReviewDecisionRecord] = {}
        self._workflow_total = 0
        self._workflow_escalated = 0
        self._decision_outcomes: dict[str, int] = {"approved": 0, "rejected": 0}

    def save_task(self, task: ReviewTask) -> None:
        with self._lock:
            self._tasks[task.id] = task

    def get_task(self, task_id: UUID) -> ReviewTask | None:
        with self._lock:
            return self._tasks.get(task_id)

    def list_tasks(self) -> list[ReviewTask]:
        with self._lock:
            return list(self._tasks.values())

    def save_decision(self, decision: ReviewDecisionRecord) -> None:
        with self._lock:
            self._decisions[decision.task_id] = decision

    def get_decision(self, task_id: UUID) -> ReviewDecisionRecord | None:
        with self._lock:
            return self._decisions.get(task_id)

    def increment_decision_outcome(self, decision: str) -> None:
        with self._lock:
            if decision in self._decision_outcomes:
                self._decision_outcomes[decision] += 1

    def record_workflow(self, *, escalated: bool) -> None:
        with self._lock:
            self._workflow_total += 1
            if escalated:
                self._workflow_escalated += 1

    def get_state(self) -> ReviewRuntimeState:
        with self._lock:
            return ReviewRuntimeState(
                workflow_total=self._workflow_total,
                workflow_escalated=self._workflow_escalated,
                approved_outcomes=self._decision_outcomes["approved"],
                rejected_outcomes=self._decision_outcomes["rejected"],
            )
