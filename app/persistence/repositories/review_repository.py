from __future__ import annotations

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
        event_version: int = 1,
    ) -> ReviewTaskModel:
        task = ReviewTaskModel(
            semantic_assertion_id=semantic_assertion_id,
            status=status,
            priority=priority,
            reason=reason,
            assignee=assignee,
            resolution_note=resolution_note,
            evidence=evidence or {},
            event_version=event_version,
        )
        self.session.add(task)
        self.session.flush()
        return task

    def list_open_tasks(self) -> list[ReviewTaskModel]:
        return self.session.query(ReviewTaskModel).filter(ReviewTaskModel.status == "open").all()
