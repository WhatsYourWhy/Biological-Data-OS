from __future__ import annotations

from uuid import uuid4

import pytest

from app.domain.enums import ReviewStatus, ReviewType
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
    task = service.open_task(semantic_assertion_ref=uuid4(), reason="manual")
    service.resolve_task(task.id, actor="reviewer:ops", decision="approved")

    with pytest.raises(ValueError, match="invalid_review_transition"):
        service.resolve_task(task.id, actor="reviewer:ops", decision="approved")


def test_review_resolution_captures_structured_resolution_and_audit_links() -> None:
    service = ReviewService()
    task = service.open_task(
        semantic_assertion_ref=uuid4(),
        reason="escalation_trigger:sensitive_join",
        review_type=ReviewType.INFERRED_PROMOTION,
        subject_ref="can-44",
    )

    resolved = service.resolve_task(
        task.id,
        actor="reviewer:ops",
        decision="approved",
        resolution_code="promote_after_review",
        resolution_evidence_refs=["ev:case-44", "ev:sop-7"],
        affects_canonical_version_refs=["canonical:can-44:v3"],
        affects_semantic_version_refs=["semantic:sem-44:v2"],
        affects_lineage_event_refs=["lineage:wf-44:event:semantic_assertion.approved"],
    )

    assert resolved.resolution_code == "promote_after_review"
    assert resolved.resolution_evidence_refs == ["ev:case-44", "ev:sop-7"]
    assert resolved.affects_canonical_version_refs == ["canonical:can-44:v3"]
    assert resolved.affects_semantic_version_refs == ["semantic:sem-44:v2"]
    assert resolved.affects_lineage_event_refs == ["lineage:wf-44:event:semantic_assertion.approved"]

    events = service.lineage_service.list_events_for_workflow("manual")
    resolved_event = [event for event in events if event.event_name == "review_task.resolved"][-1]
    assert resolved_event.metadata["affects_canonical_version_refs"] == ["canonical:can-44:v3"]
    assert resolved_event.metadata["affects_semantic_version_refs"] == ["semantic:sem-44:v2"]
    assert resolved_event.metadata["affects_lineage_event_refs"] == ["lineage:wf-44:event:semantic_assertion.approved"]


def test_open_task_deduplicates_same_open_semantic_assertion() -> None:
    service = ReviewService()
    semantic_assertion_ref = uuid4()

    first = service.open_task(semantic_assertion_ref=semantic_assertion_ref, reason="ambiguous_mapping:crp")
    second = service.open_task(semantic_assertion_ref=semantic_assertion_ref, reason="ambiguous_mapping:crp")

    assert first.id == second.id

    events = service.lineage_service.list_events_for_workflow("manual")
    assert sum(1 for event in events if event.event_name == "review_task.opened") == 1
    assert sum(1 for event in events if event.event_name == "review_task.duplicate_detected") == 1
