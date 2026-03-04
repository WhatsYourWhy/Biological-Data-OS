import pytest

from app.services.errors import LineageCompletenessError
from app.services.lineage_service import LineageService


def test_lineage_completeness_guard_raises_when_required_events_missing() -> None:
    service = LineageService()
    with pytest.raises(LineageCompletenessError):
        with service.enforce_completeness(action="review.open_task"):
            pass


def test_lineage_entity_and_workflow_queries_and_hash_chain_export() -> None:
    ingest = LineageService()
    from uuid import uuid4

    entity_id = uuid4()
    ingest.append_event(
        "workflow_run.started",
        operation_name="ingest",
        operation_version="1.0.0",
        workflow_run_id="wf-1",
    )
    from app.domain.common import RecordReference
    from app.domain.enums import RecordType

    ingest.append_event(
        "canonical_record.created",
        operation_name="ingest",
        operation_version="1.0.0",
        workflow_run_id="wf-1",
        output_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=entity_id)],
    )
    ingest.append_event(
        "workflow_run.completed",
        operation_name="ingest",
        operation_version="1.0.0",
        workflow_run_id="wf-1",
    )

    by_workflow = ingest.list_events_for_workflow("wf-1")
    by_entity = ingest.list_events_for_entity(record_type="canonical", record_id=str(entity_id))
    exported = ingest.export_audit_bundle(workflow_run_id="wf-1")

    assert len(by_workflow) == 3
    assert len(by_entity) == 1
    assert exported["event_count"] == 3
    assert exported["final_hash"] != "GENESIS"
    assert exported["events"][1]["previous_hash"] == exported["events"][0]["event_hash"]


def test_audit_export_rejects_incomplete_workflow_lineage() -> None:
    service = LineageService()
    service.append_event(
        "workflow_run.started",
        operation_name="pipeline",
        operation_version="1.0.0",
        workflow_run_id="wf-incomplete",
    )

    with pytest.raises(LineageCompletenessError, match="missing_lineage_events:audit_export"):
        service.export_audit_bundle(workflow_run_id="wf-incomplete")
