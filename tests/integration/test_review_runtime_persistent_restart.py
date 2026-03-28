from __future__ import annotations

from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base
from app.persistence.repositories.runtime_state_repository import PersistentReviewRuntimeRepository
from app.services.review_service import ReviewService


def test_persistent_review_runtime_repository_survives_service_restart(tmp_path) -> None:
    db_path = tmp_path / "review-runtime-restart.db"
    engine = create_engine(f"sqlite:///{db_path}", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)

    session_a = SessionLocal()
    service_a = ReviewService(runtime_repository=PersistentReviewRuntimeRepository(session=session_a))
    task = service_a.open_task(semantic_assertion_ref=uuid4(), reason="needs_review")
    service_a.track_workflow_escalation(escalated=True)
    service_a.resolve_task(task.id, actor="reviewer:ops", decision="approved")
    session_a.commit()
    session_a.close()

    session_b = SessionLocal()
    service_b = ReviewService(runtime_repository=PersistentReviewRuntimeRepository(session=session_b))
    persisted_tasks = service_b.list_tasks()
    persisted_decision = service_b.get_decision(task.id)
    persisted_metrics = service_b.observability_metrics()
    session_b.close()

    assert len(persisted_tasks) == 1
    assert persisted_tasks[0].id == task.id
    assert persisted_decision is not None
    assert persisted_decision.task_id == task.id
    assert persisted_metrics["workflow_total"] == 1
    assert persisted_metrics["workflow_escalated"] == 1
    assert persisted_metrics["approved_outcomes"] == 1
