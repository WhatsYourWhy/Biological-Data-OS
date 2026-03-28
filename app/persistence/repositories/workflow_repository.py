from __future__ import annotations

from sqlalchemy import and_, func, select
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
        latest_run = (
            self.session.query(WorkflowRunModel.run_version)
            .filter(WorkflowRunModel.workflow_run_id == workflow_run_id)
            .order_by(WorkflowRunModel.run_version.desc())
            .limit(1)
            .one_or_none()
        )
        workflow_run = WorkflowRunModel(
            workflow_run_id=workflow_run_id,
            run_version=((latest_run[0] if latest_run else 0) + 1),
            status=status,
            run_metadata=metadata or {},
            event_version=event_version,
        )
        self.session.add(workflow_run)
        self.session.flush()
        return workflow_run

    def get_by_workflow_id(self, workflow_run_id: str) -> WorkflowRunModel | None:
        return (
            self.session.query(WorkflowRunModel)
            .filter(WorkflowRunModel.workflow_run_id == workflow_run_id)
            .order_by(WorkflowRunModel.run_version.desc())
            .limit(1)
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

    def list_latest_runs(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[WorkflowRunModel], int]:
        latest_per_workflow = (
            select(
                WorkflowRunModel.workflow_run_id.label("workflow_run_id"),
                func.max(WorkflowRunModel.run_version).label("max_version"),
            )
            .group_by(WorkflowRunModel.workflow_run_id)
            .subquery()
        )
        latest_runs_query = (
            select(WorkflowRunModel)
            .join(
                latest_per_workflow,
                and_(
                    WorkflowRunModel.workflow_run_id == latest_per_workflow.c.workflow_run_id,
                    WorkflowRunModel.run_version == latest_per_workflow.c.max_version,
                ),
            )
            .order_by(WorkflowRunModel.updated_at.desc(), WorkflowRunModel.workflow_run_id.asc())
        )
        if status is not None:
            latest_runs_query = latest_runs_query.where(WorkflowRunModel.status == status)

        total = self.session.execute(select(func.count()).select_from(latest_runs_query.subquery())).scalar_one()
        rows = self.session.execute(latest_runs_query.limit(limit).offset(offset)).scalars().all()
        return rows, total
