from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.domain.review import ReviewTask
from app.persistence.models import ReviewTaskModel, WorkflowRunModel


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


class PersistentReviewRuntimeRepository(ReviewRuntimeRepository):
    _WORKFLOW_RUNTIME_ID = "__review_runtime__"
    _DECISION_OUTCOME_RUNTIME_ID = "__review_runtime_decision__"

    def __init__(self, session: Session) -> None:
        self._session = session

    def save_task(self, task: ReviewTask) -> None:
        latest_version = (
            self._session.query(func.max(ReviewTaskModel.task_version))
            .filter(ReviewTaskModel.task_id == str(task.id))
            .scalar()
            or 0
        )
        model = ReviewTaskModel(
            task_id=str(task.id),
            task_version=latest_version + 1,
            semantic_assertion_id=task.semantic_assertion_ref,
            status=task.status.value,
            priority=task.priority.value,
            reason=task.reason,
            validation_outcome=task.validation_outcome.value,
            validation_stages=[],
            assignee=task.assignee,
            resolution_note=task.resolution_note,
            evidence={
                "reason_codes": task.reason_codes,
                "evidence_refs": task.evidence_refs,
                "candidate_evidence": task.candidate_evidence,
                "review_class": task.review_class.value,
                "review_type": task.review_type.value,
                "subject_ref": task.subject_ref,
                "resolution_code": task.resolution_code,
                "resolution_evidence_refs": task.resolution_evidence_refs,
                "affects_canonical_version_refs": task.affects_canonical_version_refs,
                "affects_semantic_version_refs": task.affects_semantic_version_refs,
                "affects_lineage_event_refs": task.affects_lineage_event_refs,
            },
            event_version=1,
        )
        self._session.add(model)
        self._session.flush()

    def get_task(self, task_id: UUID) -> ReviewTask | None:
        latest = self._latest_task_models()
        model = latest.get(str(task_id))
        if model is None:
            return None
        return self._model_to_domain(model)

    def list_tasks(self) -> list[ReviewTask]:
        latest = self._latest_task_models()
        return [self._model_to_domain(model) for model in latest.values()]

    def save_decision(self, decision: ReviewDecisionRecord) -> None:
        model = (
            self._session.query(ReviewTaskModel)
            .filter(ReviewTaskModel.task_id == str(decision.task_id))
            .order_by(ReviewTaskModel.task_version.desc())
            .first()
        )
        if model is None:
            return
        evidence = dict(model.evidence or {})
        evidence["decision_record"] = {
            "task_id": str(decision.task_id),
            "decision": decision.decision,
            "actor": decision.actor,
            "note": decision.note,
            "resolution_code": decision.resolution_code,
            "resolution_evidence_refs": decision.resolution_evidence_refs or [],
            "affects_canonical_version_refs": decision.affects_canonical_version_refs or [],
            "affects_semantic_version_refs": decision.affects_semantic_version_refs or [],
            "affects_lineage_event_refs": decision.affects_lineage_event_refs or [],
        }
        model.evidence = evidence
        self._session.flush()

    def get_decision(self, task_id: UUID) -> ReviewDecisionRecord | None:
        model = (
            self._session.query(ReviewTaskModel)
            .filter(ReviewTaskModel.task_id == str(task_id))
            .order_by(ReviewTaskModel.task_version.desc())
            .first()
        )
        if model is None:
            return None
        raw = (model.evidence or {}).get("decision_record")
        if raw is None:
            return None
        return ReviewDecisionRecord(
            task_id=UUID(str(raw["task_id"])),
            decision=str(raw["decision"]),
            actor=str(raw["actor"]),
            note=raw.get("note"),
            resolution_code=raw.get("resolution_code"),
            resolution_evidence_refs=list(raw.get("resolution_evidence_refs") or []),
            affects_canonical_version_refs=list(raw.get("affects_canonical_version_refs") or []),
            affects_semantic_version_refs=list(raw.get("affects_semantic_version_refs") or []),
            affects_lineage_event_refs=list(raw.get("affects_lineage_event_refs") or []),
        )

    def increment_decision_outcome(self, decision: str) -> None:
        if decision not in {"approved", "rejected"}:
            return
        latest_version = (
            self._session.query(func.max(WorkflowRunModel.run_version))
            .filter(WorkflowRunModel.workflow_run_id == self._DECISION_OUTCOME_RUNTIME_ID)
            .scalar()
            or 0
        )
        self._session.add(
            WorkflowRunModel(
                workflow_run_id=self._DECISION_OUTCOME_RUNTIME_ID,
                run_version=latest_version + 1,
                status="active",
                run_metadata={"decision": decision},
                event_version=1,
            )
        )
        self._session.flush()

    def record_workflow(self, *, escalated: bool) -> None:
        latest_version = (
            self._session.query(func.max(WorkflowRunModel.run_version))
            .filter(WorkflowRunModel.workflow_run_id == self._WORKFLOW_RUNTIME_ID)
            .scalar()
            or 0
        )
        self._session.add(
            WorkflowRunModel(
                workflow_run_id=self._WORKFLOW_RUNTIME_ID,
                run_version=latest_version + 1,
                status="active",
                run_metadata={"escalated": escalated},
                event_version=1,
            )
        )
        self._session.flush()

    def get_state(self) -> ReviewRuntimeState:
        workflow_total = (
            self._session.query(func.count(WorkflowRunModel.id))
            .filter(WorkflowRunModel.workflow_run_id == self._WORKFLOW_RUNTIME_ID)
            .scalar()
            or 0
        )
        workflow_escalated = (
            self._session.query(func.count(WorkflowRunModel.id))
            .filter(
                WorkflowRunModel.workflow_run_id == self._WORKFLOW_RUNTIME_ID,
                WorkflowRunModel.run_metadata["escalated"].as_boolean() == True,  # noqa: E712
            )
            .scalar()
            or 0
        )
        approved_outcomes = (
            self._session.query(func.count(WorkflowRunModel.id))
            .filter(
                WorkflowRunModel.workflow_run_id == self._DECISION_OUTCOME_RUNTIME_ID,
                WorkflowRunModel.run_metadata["decision"].as_string() == "approved",
            )
            .scalar()
            or 0
        )
        rejected_outcomes = (
            self._session.query(func.count(WorkflowRunModel.id))
            .filter(
                WorkflowRunModel.workflow_run_id == self._DECISION_OUTCOME_RUNTIME_ID,
                WorkflowRunModel.run_metadata["decision"].as_string() == "rejected",
            )
            .scalar()
            or 0
        )
        return ReviewRuntimeState(
            workflow_total=int(workflow_total),
            workflow_escalated=int(workflow_escalated),
            approved_outcomes=int(approved_outcomes),
            rejected_outcomes=int(rejected_outcomes),
        )

    def _latest_task_models(self) -> dict[str, ReviewTaskModel]:
        rows = (
            self._session.query(ReviewTaskModel)
            .order_by(ReviewTaskModel.task_id.asc(), ReviewTaskModel.task_version.desc())
            .all()
        )
        latest: dict[str, ReviewTaskModel] = {}
        for row in rows:
            latest.setdefault(row.task_id, row)
        return latest

    @staticmethod
    def _model_to_domain(model: ReviewTaskModel) -> ReviewTask:
        evidence = model.evidence or {}
        return ReviewTask(
            id=UUID(model.task_id),
            semantic_assertion_ref=model.semantic_assertion_id,
            review_class=evidence.get("review_class", "governance"),
            review_type=evidence.get("review_type", "semantic_mapping"),
            subject_ref=evidence.get("subject_ref"),
            status=model.status,
            priority=model.priority,
            reason=model.reason,
            reason_codes=list(evidence.get("reason_codes") or []),
            evidence_refs=list(evidence.get("evidence_refs") or []),
            candidate_evidence=list(evidence.get("candidate_evidence") or []),
            assignee=model.assignee,
            resolution_note=model.resolution_note,
            resolution_code=evidence.get("resolution_code"),
            resolution_evidence_refs=list(evidence.get("resolution_evidence_refs") or []),
            affects_canonical_version_refs=list(evidence.get("affects_canonical_version_refs") or []),
            affects_semantic_version_refs=list(evidence.get("affects_semantic_version_refs") or []),
            affects_lineage_event_refs=list(evidence.get("affects_lineage_event_refs") or []),
            validation_outcome=model.validation_outcome,
        )
