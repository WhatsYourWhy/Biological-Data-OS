from __future__ import annotations

from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base
from app.persistence.repositories.runtime_state_repository import (
    InMemoryReviewRuntimeRepository,
    PersistentReviewRuntimeRepository,
)
from app.services.lineage_service import LineageService
from app.services.review_service import ReviewService
from app.services.runtime import RuntimeContainer


def test_review_service_state_survives_service_reinstantiation() -> None:
    runtime_repo = InMemoryReviewRuntimeRepository()
    service_a = ReviewService(runtime_repository=runtime_repo)

    task = service_a.open_task(semantic_assertion_ref=uuid4(), reason="needs_review")
    service_a.track_workflow_escalation(escalated=True)
    service_a.resolve_task(task.id, actor="reviewer:ops", decision="approved")

    service_b = ReviewService(runtime_repository=runtime_repo)

    assert len(service_b.list_tasks()) == 1
    assert service_b.get_decision(task.id) is not None
    assert service_b.observability_metrics()["approved_outcomes"] == 1


def test_lineage_service_events_survive_service_reinstantiation_with_db_session() -> None:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)

    session_a = SessionLocal()
    service_a = LineageService(session=session_a)
    service_a.append_event(
        "workflow_run.started",
        operation_name="pipeline",
        operation_version="1.0.0",
        workflow_run_id="wf-restart",
    )
    session_a.commit()
    session_a.close()

    session_b = SessionLocal()
    service_b = LineageService(session=session_b)
    events = service_b.list_events_for_workflow("wf-restart")

    assert len(events) == 1
    assert events[0].event_name == "workflow_run.started"

    session_b.close()


def test_runtime_container_supports_persistent_review_runtime_repository(monkeypatch) -> None:
    monkeypatch.setenv("REVIEW_RUNTIME_REPOSITORY", "persistent")
    container = RuntimeContainer()

    engine = create_engine("sqlite:///:memory:", future=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)
    session = SessionLocal()
    repository = container.create_review_runtime_repository(session=session)

    assert isinstance(repository, PersistentReviewRuntimeRepository)

    session.close()


def test_persistent_review_runtime_repository_tracks_decision_outcomes_independently() -> None:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)

    session = SessionLocal()
    repository = PersistentReviewRuntimeRepository(session=session)
    repository.increment_decision_outcome("approved")
    repository.increment_decision_outcome("rejected")
    repository.increment_decision_outcome("approved")
    repository.increment_decision_outcome("escalated")

    state = repository.get_state()

    assert state.approved_outcomes == 2
    assert state.rejected_outcomes == 1
    session.close()
