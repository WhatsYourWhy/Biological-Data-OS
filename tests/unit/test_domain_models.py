from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.canonical import CanonicalRecord
from app.domain.common import RecordReference, TimestampedModel
from app.domain.enums import RecordType, ReviewPriority, ReviewStatus, SemanticState
from app.domain.lineage import LineageEvent
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.domain.source import SourceRecord


def test_source_record_requires_payload() -> None:
    with pytest.raises(ValidationError):
        SourceRecord(source_system="lims", source_record_id="src-1")


def test_timestamped_model_rejects_invalid_time_order() -> None:
    with pytest.raises(ValidationError):
        TimestampedModel(
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC) - timedelta(seconds=1),
        )


@pytest.mark.parametrize(
    "state,kwargs",
    [
        (SemanticState.ASSERTED, {}),
        (SemanticState.CANONICALIZED, {"canonicalized_value": {"name": "canonical"}}),
        (SemanticState.INFERRED, {"inferred_value": {"confidence": 0.91}}),
        (SemanticState.REJECTED, {"rejected_reason": "conflict with trusted source"}),
    ],
)
def test_semantic_assertion_valid_states(state: SemanticState, kwargs: dict[str, object]) -> None:
    model = SemanticAssertion(
        canonical_record_ref=uuid4(),
        state=state,
        asserted_value={"name": "source"},
        **kwargs,
    )

    assert model.asserted_value == {"name": "source"}


def test_semantic_assertion_rejects_missing_state_payload() -> None:
    with pytest.raises(ValidationError):
        SemanticAssertion(
            canonical_record_ref=uuid4(),
            state=SemanticState.CANONICALIZED,
            asserted_value={"name": "source"},
        )


def test_canonical_and_lineage_models_capture_provenance() -> None:
    input_ref = RecordReference(record_type=RecordType.INGEST, record_id=uuid4())
    output_ref = RecordReference(record_type=RecordType.CANONICAL, record_id=uuid4())

    canonical = CanonicalRecord(
        canonical_id="can-1",
        ingest_record_ref=uuid4(),
        canonical_payload={"field": "value"},
        operation_name="normalize_record",
        operation_version="1.0.0",
        workflow_run_id="run-123",
        metadata={"rule": "default"},
        input_refs=[input_ref],
        output_refs=[output_ref],
    )

    lineage = LineageEvent(
        event_name="canonicalized",
        operation_name="normalize_record",
        operation_version="1.0.0",
        workflow_run_id="run-123",
        metadata={"stage": "canonical"},
        input_refs=[input_ref],
        output_refs=[output_ref],
    )

    assert canonical.provenance is not None
    assert canonical.provenance.operation_name == "normalize_record"
    assert lineage.provenance is not None
    assert lineage.provenance.workflow_run_id == "run-123"


def test_review_task_enum_values() -> None:
    review_task = ReviewTask(
        semantic_assertion_ref=uuid4(),
        reason="ambiguous mapping",
        status=ReviewStatus.OPEN,
        priority=ReviewPriority.HIGH,
    )

    assert review_task.status is ReviewStatus.OPEN
    assert review_task.priority is ReviewPriority.HIGH
