from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from app.domain.common import RecordReference
from app.domain.enums import RecordType
from app.services.lineage_service import LineageService


def test_in_memory_events_preserve_record_reference_objects() -> None:
    service = LineageService()
    input_ref = RecordReference(record_type=RecordType.SOURCE, record_id=uuid4())
    output_ref = RecordReference(record_type=RecordType.INGEST, record_id=uuid4())

    event = service.append_event(
        "ingest.received",
        operation_name="ingest_service",
        operation_version="1.0.0",
        workflow_run_id="wf-refs-1",
        input_refs=[input_ref],
        output_refs=[output_ref],
    )

    assert event.input_refs[0].record_id == input_ref.record_id
    assert event.output_refs[0].record_id == output_ref.record_id


def test_model_to_event_normalizes_string_actor_metadata() -> None:
    service = LineageService()
    created_at = datetime.now(UTC)
    model = SimpleNamespace(
        id=uuid4(),
        event_name="review_task.resolved",
        operation_name="review_service",
        operation_version="1.0.0",
        input_refs=[],
        output_refs=[],
        event_metadata={"actor": "reviewer:ops-1"},
        created_at=created_at,
        workflow_run=SimpleNamespace(workflow_run_id="wf-legacy-actor"),
    )

    event = service._model_to_event(model)

    assert event.actor.actor_id == "reviewer:ops-1"
    assert event.actor.actor_type == "service"
