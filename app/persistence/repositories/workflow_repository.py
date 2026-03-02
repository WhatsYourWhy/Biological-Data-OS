from __future__ import annotations

from sqlalchemy import func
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
        current_version = (
            self.session.query(func.max(WorkflowRunModel.run_version))
            .filter(WorkflowRunModel.workflow_run_id == workflow_run_id)
            .scalar()
        )
        workflow_run = WorkflowRunModel(
            workflow_run_id=workflow_run_id,
            run_version=(current_version or 0) + 1,
            status=status,
            run_metadata=metadata or {},
            event_version=event_version,
        )
        self.session.add(workflow_run)
        self.session.flush()
        return workflow_run

    def get_by_workflow_id(self, workflow_run_id: str) -> WorkflowRunModel | None:
        latest_version = (
            self.session.query(func.max(WorkflowRunModel.run_version))
            .filter(WorkflowRunModel.workflow_run_id == workflow_run_id)
            .scalar()
        )
        if latest_version is None:
            return None
        return (
            self.session.query(WorkflowRunModel)
            .filter(
                WorkflowRunModel.workflow_run_id == workflow_run_id,
                WorkflowRunModel.run_version == latest_version,
            )
            .one_or_none()
        )

    def set_status(self, workflow_run_id: str, status: str) -> WorkflowRunModel | None:
        workflow_run = self.get_by_workflow_id(workflow_run_id)
        if workflow_run is None:
            return None
        return self.create_run(
            workflow_run_id=workflow_run_id,
            status=status,
            metadata=workflow_run.run_metadata,
            event_version=workflow_run.event_version,
        )
