import json
from uuid import UUID

from app.domain.enums import SemanticState
from app.services.pipeline_service import PipelineService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService


def test_pipeline_evaluates_escalation_triggers_before_finalization() -> None:
    pipeline = PipelineService()

    result = pipeline.run(
        json.dumps({"sample_id": "S-77", "subject_id": "P-77", "analyte": "crp", "value": 8.2, "unit": "mg/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-77", "submission_impacting": True},
        canonical_id="can-77",
        workflow_run_id="wf-esc-77",
        batch_id="batch-77",
    )

    assert result.semantic_assertion.state == SemanticState.REJECTED
    assert result.review_task is not None
    assert "ambiguous_mapping" in result.review_task.reason_codes
    assert "submission_impacting_workflow" in result.review_task.reason_codes
    assert result.review_task.candidate_evidence

    events = pipeline.lineage_service.list_events_for_workflow("wf-esc-77")
    event_names = [event.event_name for event in events]
    assert "workflow_run.escalation_evaluated" in event_names
    assert event_names.index("workflow_run.escalation_evaluated") < event_names.index("review_task.opened")


def test_pipeline_creates_review_task_for_sensitive_join_trigger() -> None:
    pipeline = PipelineService()

    result = pipeline.run(
        json.dumps({"sample_id": "S-88", "subject_id": "P-88", "analyte": "glucose", "value": 4.4, "unit": "mg/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-88", "sensitive_join": True},
        canonical_id="can-88",
        workflow_run_id="wf-esc-88",
        batch_id="batch-88",
    )

    assert result.semantic_assertion.state == SemanticState.CANONICALIZED
    assert result.review_task is not None
    assert result.review_task.reason == "escalation_trigger:sensitive_join"
    assert result.review_task.reason_codes == ["sensitive_join"]


def test_review_observability_metrics_track_escalation_and_decisions() -> None:
    review = ReviewService()
    review.track_workflow_escalation(escalated=True)
    review.track_workflow_escalation(escalated=False)

    task = review.open_task(
        semantic_assertion_ref=UUID("11111111-1111-1111-1111-111111111111"),
        reason="manual",
    )
    review.resolve_task(task.id, actor="reviewer:ops", decision="approved")

    task2 = review.open_task(
        semantic_assertion_ref=UUID("22222222-2222-2222-2222-222222222222"),
        reason="manual-2",
    )
    review.resolve_task(task2.id, actor="reviewer:ops", decision="rejected")

    metrics = review.observability_metrics()

    assert metrics["workflow_total"] == 2
    assert metrics["workflow_escalated"] == 1
    assert metrics["escalation_rate"] == 0.5
    assert metrics["approved_outcomes"] == 1
    assert metrics["rejected_outcomes"] == 1


def test_inferred_with_review_trigger_routes_to_governed_review_task() -> None:
    pipeline = PipelineService(
        semantic_service=SemanticResolutionService(
            term_index={},
            ranked_mapper=lambda _payload: ["LOINC:9999-9"],
        )
    )

    result = pipeline.run(
        json.dumps({"sample_id": "S-101", "subject_id": "P-101", "analyte": "unknown", "value": 1.0, "unit": "mg/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-101", "sensitive_join": True},
        canonical_id="can-101",
        workflow_run_id="wf-esc-101",
        batch_id="batch-101",
    )

    assert result.semantic_assertion.state == SemanticState.INFERRED
    assert result.review_task is not None
    assert result.review_task.review_type.value == "inferred_promotion"
    assert result.review_task.assignee == "reviewer:queue"
    assert result.review_task.evidence_refs
