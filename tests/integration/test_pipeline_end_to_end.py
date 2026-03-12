import json

import pytest

from app.domain.enums import SemanticState
from app.services.errors import PolicyCheckFailedError, UnresolvedSemanticMappingError
from app.services.pipeline_service import PipelineService
from app.services.semantic_resolution_service import SemanticResolutionService


def test_pipeline_happy_path_deterministic_mapping() -> None:
    pipeline = PipelineService()

    payload = json.dumps(
        {
            "sample_id": "S-001",
            "subject_id": "P-001",
            "analyte": "glucose",
            "value": 1.2,
            "unit": "g/l",
        }
    ).encode("utf-8")

    result = pipeline.run(
        payload,
        media_type="application/json",
        source_metadata={"source": "lab-a"},
        canonical_id="can-100",
        workflow_run_id="wf-happy",
        batch_id="batch-1",
    )

    assert result.semantic_assertion.state == SemanticState.CANONICALIZED
    assert result.semantic_assertion.canonicalized_value is not None
    assert result.semantic_assertion.canonicalized_value["semantic_code"] == "LOINC:2345-7"
    assert result.review_task is None

    event_names = [event.event_name for event in pipeline.lineage_service.list_events()]
    assert "workflow_run.started" in event_names
    assert "canonical_record.created" in event_names
    assert "semantic_assertion.created" in event_names
    assert "workflow_run.completed" in event_names

    for event in pipeline.lineage_service.list_events():
        assert event.workflow_run_id == "wf-happy"
        if not event.event_name.startswith("policy.workflow_mount"):
            assert "causation_id" in event.metadata


def test_pipeline_ambiguity_path_creates_review_task() -> None:
    pipeline = PipelineService()

    payload = json.dumps(
        {
            "sample_id": "S-002",
            "subject_id": "P-010",
            "analyte": "crp",
            "value": 5.2,
            "unit": "mg/l",
        }
    ).encode("utf-8")

    result = pipeline.run(
        payload,
        media_type="application/json",
        source_metadata={"source": "lab-b"},
        canonical_id="can-200",
        workflow_run_id="wf-ambiguous",
        batch_id="batch-2",
    )

    assert result.semantic_assertion.state == SemanticState.REJECTED
    assert result.review_task is not None
    assert result.review_task.reason == "ambiguous_mapping:crp"

    event_names = [event.event_name for event in pipeline.lineage_service.list_events()]
    assert "review_task.opened" in event_names


def test_pipeline_hard_fail_unresolved_semantic_mapping() -> None:
    pipeline = PipelineService()

    payload = json.dumps(
        {
            "sample_id": "S-003",
            "subject_id": "P-011",
            "analyte": "unknown-marker",
            "value": 10,
            "unit": "mg/l",
        }
    ).encode("utf-8")

    with pytest.raises(UnresolvedSemanticMappingError):
        pipeline.run(
            payload,
            media_type="application/json",
            source_metadata={"source": "lab-c"},
            canonical_id="can-300",
            workflow_run_id="wf-blocked",
            batch_id="batch-3",
        )

    blocked_events = pipeline.lineage_service.list_events(event_prefix="workflow_run.blocked")
    assert blocked_events
    assert blocked_events[0].workflow_run_id == "wf-blocked"
    assert blocked_events[0].metadata["reason"] == "unresolved_semantic_mapping:unknown-marker"


def test_pipeline_inferred_promotion_review_requires_resolution_artifacts() -> None:
    pipeline = PipelineService(
        semantic_service=SemanticResolutionService(
            term_index={},
            ranked_mapper=lambda _payload: ["LOINC:9999-9"],
        )
    )

    result = pipeline.run(
        json.dumps({"sample_id": "S-500", "subject_id": "P-500", "analyte": "unknown", "value": 1.0, "unit": "mg/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-500", "sensitive_join": True},
        canonical_id="can-500",
        workflow_run_id="wf-500",
        batch_id="batch-500",
    )

    assert result.review_task is not None

    with pytest.raises(PolicyCheckFailedError, match="review_record_required"):
        pipeline.review_service.resolve_task(result.review_task.id, actor="reviewer:ops", decision="approved")
