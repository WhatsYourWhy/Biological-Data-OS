from __future__ import annotations

import json

from app.domain.enums import SemanticState
from app.services.pipeline_service import PipelineService


def _run_pipeline(*, analyte: str, source_metadata: dict[str, object] | None = None, workflow_run_id: str) -> tuple[PipelineService, object]:
    pipeline = PipelineService()
    result = pipeline.run(
        json.dumps(
            {
                "sample_id": f"S-{workflow_run_id}",
                "subject_id": f"P-{workflow_run_id}",
                "analyte": analyte,
                "value": 4.2,
                "unit": "mg/l",
            }
        ).encode("utf-8"),
        media_type="application/json",
        source_metadata={"source": "lab-review-tests", **(source_metadata or {})},
        canonical_id=f"can-{workflow_run_id}",
        workflow_run_id=workflow_run_id,
        batch_id="batch-review",
    )
    return pipeline, result


def test_review_task_created_for_ambiguous_mapping_with_policy_and_lineage_artifacts() -> None:
    pipeline, result = _run_pipeline(analyte="crp", workflow_run_id="wf-review-ambiguous")

    assert result.semantic_assertion.state == SemanticState.REJECTED
    assert result.review_task is not None
    assert result.review_task.reason == "ambiguous_mapping:crp"
    assert result.review_task.reason_codes == ["ambiguous_mapping"]

    events = pipeline.lineage_service.list_events_for_workflow("wf-review-ambiguous")
    review_event = next(event for event in events if event.event_name == "review_task.opened")
    policy_event = next(event for event in events if event.event_name == "policy.semantic_resolution.evaluated")

    assert policy_event.metadata["decision"]["check_point"] == "semantic_resolution.confidence"
    assert policy_event.metadata["decision"]["allowed"] is True
    assert review_event.metadata["reason"] == "ambiguous_mapping:crp"
    assert review_event.metadata["reason_codes"] == ["ambiguous_mapping"]
    assert review_event.metadata["review_type"] == "semantic_mapping"
    assert review_event.metadata["priority"] == "high"
    assert review_event.metadata["candidate_evidence"] == [{"rejected_reason": "ambiguous_mapping:crp"}]


def test_review_task_created_when_policy_escalation_trigger_is_met_without_ambiguity() -> None:
    pipeline, result = _run_pipeline(
        analyte="glucose",
        source_metadata={"sensitive_join": True, "join_context": {"contains_sensitive": True}},
        workflow_run_id="wf-review-escalation",
    )

    assert result.semantic_assertion.state == SemanticState.CANONICALIZED
    assert result.review_task is not None
    assert result.review_task.reason == "escalation_trigger:sensitive_join"
    assert result.review_task.reason_codes == ["sensitive_join"]

    events = pipeline.lineage_service.list_events_for_workflow("wf-review-escalation")
    review_event = next(event for event in events if event.event_name == "review_task.opened")

    assert review_event.metadata["review_type"] == "escalation"
    assert review_event.metadata["reason_codes"] == ["sensitive_join"]
    assert review_event.metadata["candidate_evidence"] == [{"join_context": {"contains_sensitive": True}}]


def test_deterministic_exact_match_path_does_not_create_review_task_or_review_artifacts() -> None:
    pipeline, result = _run_pipeline(analyte="glucose", workflow_run_id="wf-review-noop")

    assert result.semantic_assertion.state == SemanticState.CANONICALIZED
    assert result.review_task is None

    events = pipeline.lineage_service.list_events_for_workflow("wf-review-noop")
    event_names = [event.event_name for event in events]

    assert "policy.semantic_resolution.evaluated" in event_names
    assert "workflow_run.escalation_evaluated" in event_names
    assert "review_task.opened" not in event_names
