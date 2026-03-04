from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.domain.enums import ValidationOutcome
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
        validation_outcome: ValidationOutcome = ValidationOutcome.REVIEW_REQUIRED,
        validation_stages: list[dict] | None = None,
        event_version: int = 1,
        task_id: str | None = None,
    ) -> ReviewTaskModel:
        stable_task_id = task_id or str(uuid.uuid4())
        latest_task = (
            self.session.query(ReviewTaskModel.task_version)
            .filter(ReviewTaskModel.task_id == stable_task_id)
            .order_by(ReviewTaskModel.task_version.desc())
            .limit(1)
            .one_or_none()
        )

        task = ReviewTaskModel(
            task_id=stable_task_id,
            task_version=((latest_task[0] if latest_task else 0) + 1),
            semantic_assertion_id=semantic_assertion_id,
            status=status,
            priority=priority,
            reason=reason,
            assignee=assignee,
            resolution_note=resolution_note,
            evidence={**(evidence or {}), "policy_outcomes": policy_outcomes or []},
            validation_outcome=validation_outcome.value,
            validation_stages=validation_stages or [],
            event_version=event_version,
        )
        self.session.add(task)
        self.session.flush()
        return task

    def list_open_tasks(self) -> list[ReviewTaskModel]:
        return self.session.query(ReviewTaskModel).filter(ReviewTaskModel.status == "open").all()
