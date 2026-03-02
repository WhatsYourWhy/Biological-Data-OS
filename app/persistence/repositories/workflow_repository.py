from __future__ import annotations

from sqlalchemy.orm import Session

from app.persistence.models import WorkflowRunModel


class WorkflowRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_run(
        self,
        *,
        workflow_run_id: str,
        status: str = "started",
        metadata: dict | None = None,
        event_version: int = 1,
    ) -> WorkflowRunModel:
        workflow_run = WorkflowRunModel(
            workflow_run_id=workflow_run_id,
            status=status,
            run_metadata=metadata or {},
            event_version=event_version,
        )
        self.session.add(workflow_run)
        self.session.flush()
        return workflow_run

    def get_by_workflow_id(self, workflow_run_id: str) -> WorkflowRunModel | None:
        return self.session.query(WorkflowRunModel).filter(WorkflowRunModel.workflow_run_id == workflow_run_id).one_or_none()

    def set_status(self, workflow_run_id: str, status: str) -> WorkflowRunModel | None:
        workflow_run = self.get_by_workflow_id(workflow_run_id)
        if workflow_run is None:
            return None
        workflow_run.status = status
        self.session.flush()
        return workflow_run
