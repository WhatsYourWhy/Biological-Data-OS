from __future__ import annotations

from app.persistence.repositories.workflow_repository import WorkflowRepository
from app.services.contracts import WorkflowRunSummaryContract, WorkflowRunsListContract


class WorkflowService:
    def __init__(self, repository: WorkflowRepository) -> None:
        self.repository = repository

    def list_workflows(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> WorkflowRunsListContract:
        rows, total = self.repository.list_latest_runs(status=status, limit=limit, offset=offset)
        return WorkflowRunsListContract(
            workflows=[
                WorkflowRunSummaryContract(
                    workflow_id=row.workflow_run_id,
                    run_version=row.run_version,
                    status=row.status,
                    workflow_metadata=row.run_metadata,
                    version_metadata={
                        "event_version": str(row.event_version),
                        "contract_version": "v1",
                        "service_version": "1.0.0",
                    },
                )
                for row in rows
            ],
            pagination={
                "limit": limit,
                "offset": offset,
                "total": total,
                "status": status,
            },
        )
