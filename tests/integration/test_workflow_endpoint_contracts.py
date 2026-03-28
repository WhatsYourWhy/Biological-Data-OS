from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.workflows import list_workflows
from app.db import Base
from app.persistence.repositories.workflow_repository import WorkflowRepository


def _build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def test_workflow_route_contract_returns_empty_state() -> None:
    session = _build_session()

    payload = list_workflows(session=session)

    assert payload.workflows == []
    assert payload.pagination == {"limit": 50, "offset": 0, "total": 0, "status": None}


def test_workflow_route_contract_returns_latest_versions_with_filter_and_pagination() -> None:
    session = _build_session()
    workflow_repo = WorkflowRepository(session)

    workflow_repo.create_run(workflow_run_id="wf-a", status="started", metadata={"definition": "ingest"})
    workflow_repo.set_status("wf-a", "completed")
    workflow_repo.create_run(workflow_run_id="wf-b", status="started", metadata={"definition": "semantic"})
    workflow_repo.set_status("wf-b", "failed")
    workflow_repo.create_run(workflow_run_id="wf-c", status="started", metadata={"definition": "review"})
    session.commit()

    filtered = list_workflows(status="started", session=session)
    paginated = list_workflows(limit=1, offset=1, session=session)

    assert [row.workflow_id for row in filtered.workflows] == ["wf-c"]
    assert filtered.workflows[0].run_version == 1
    assert filtered.workflows[0].status == "started"
    assert filtered.workflows[0].workflow_metadata == {"definition": "review"}
    assert filtered.pagination == {"limit": 50, "offset": 0, "total": 1, "status": "started"}

    assert len(paginated.workflows) == 1
    assert paginated.pagination == {"limit": 1, "offset": 1, "total": 3, "status": None}
