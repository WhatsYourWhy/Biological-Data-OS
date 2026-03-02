from __future__ import annotations

import uuid

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.persistence.models import ReviewTaskModel


class ReviewRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_task(
        self,
        *,
        semantic_assertion_id,
        reason: str,
        status: str = "open",
        priority: str = "medium",
        assignee: str | None = None,
        resolution_note: str | None = None,
        evidence: dict | None = None,
        policy_outcomes: list[dict] | None = None,
        event_version: int = 1,
        task_id: str | None = None,
    ) -> ReviewTaskModel:
        stable_task_id = task_id or str(uuid.uuid4())
        current_version = (
            self.session.query(func.max(ReviewTaskModel.task_version))
            .filter(ReviewTaskModel.task_id == stable_task_id)
            .scalar()
        )

        task = ReviewTaskModel(
            task_id=stable_task_id,
            task_version=(current_version or 0) + 1,
            semantic_assertion_id=semantic_assertion_id,
            status=status,
            priority=priority,
            reason=reason,
            assignee=assignee,
            resolution_note=resolution_note,
            evidence={**(evidence or {}), "policy_outcomes": policy_outcomes or []},
            event_version=event_version,
        )
        self.session.add(task)
        self.session.flush()
        return task

    def list_open_tasks(self) -> list[ReviewTaskModel]:
        return self.session.query(ReviewTaskModel).filter(ReviewTaskModel.status == "open").all()
