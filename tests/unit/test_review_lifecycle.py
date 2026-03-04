from __future__ import annotations

from uuid import uuid4

import pytest

from app.domain.enums import ReviewStatus
from app.services.review_service import ReviewService


def test_reject_decision_sets_rejected_status() -> None:
    service = ReviewService()
    task = service.open_task(semantic_assertion_ref=uuid4(), reason="ambiguous_mapping:crp")

    resolved = service.resolve_task(task.id, actor="reviewer:ops", decision="rejected", note="not valid")

    assert resolved.status == ReviewStatus.REJECTED


def test_escalated_decision_emits_semantic_escalated_event() -> None:
    service = ReviewService()
    task = service.open_task(semantic_assertion_ref=uuid4(), reason="ambiguous_mapping:crp")

    resolved = service.resolve_task(task.id, actor="reviewer:ops", decision="escalated", note="needs tier-2")

    assert resolved.status == ReviewStatus.RESOLVED
    events = service.lineage_service.list_events_for_workflow("manual")
    assert events[-1].event_name == "semantic_assertion.escalated"


def test_resolve_task_cannot_transition_from_non_open_status() -> None:
    service = ReviewService()
    task = service.open_task(semantic_assertion_ref=uuid4(), reason="ambiguous_mapping:crp")
    service.resolve_task(task.id, actor="reviewer:ops", decision="approved")

    with pytest.raises(ValueError, match="invalid_review_transition"):
        service.resolve_task(task.id, actor="reviewer:ops", decision="approved")
