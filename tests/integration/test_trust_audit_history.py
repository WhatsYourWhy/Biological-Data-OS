import json

from app.services.pipeline_service import PipelineService


def test_lineage_is_append_only_and_reconstructs_full_entity_history() -> None:
    pipeline = PipelineService(
        semantic_service=None,
    )

    result = pipeline.run(
        json.dumps({"sample_id": "S-200", "subject_id": "P-200", "analyte": "crp", "value": 6.1, "unit": "mg/L"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-a", "source_record_id": "S-200"},
        canonical_id="can-200",
        workflow_run_id="wf-trust-200",
        batch_id="batch-200",
    )

    assert result.review_task is not None

    initial_events = pipeline.lineage_service.list_events_for_workflow("wf-trust-200")
    initial_ids = [event.id for event in initial_events]

    pipeline.review_service.resolve_task(
        result.review_task.id,
        actor="reviewer:ops-1",
        decision="rejected",
        note="Insufficient evidence",
        workflow_run_id="wf-trust-200",
    )

    final_events = pipeline.lineage_service.list_events_for_workflow("wf-trust-200")
    final_ids = [event.id for event in final_events]

    assert final_ids[: len(initial_ids)] == initial_ids
    assert len(final_ids) > len(initial_ids)

    raw_event = next(event for event in final_events if event.event_name == "raw_artifact.stored")
    ingest_event = next(event for event in final_events if event.event_name == "ingest.received")
    canonical_event = next(event for event in final_events if event.event_name == "canonical_record.created")
    semantic_policy_event = next(event for event in final_events if event.event_name == "policy.semantic_resolution.evaluated")
    semantic_event = next(event for event in final_events if event.event_name == "semantic_assertion.created")
    review_open_event = next(event for event in final_events if event.event_name == "review_task.opened")
    review_resolved_event = next(event for event in final_events if event.event_name == "review_task.resolved")
    semantic_rejected_event = next(event for event in final_events if event.event_name == "semantic_assertion.rejected")

    assert ingest_event.input_refs[0].record_id == raw_event.output_refs[0].record_id
    assert canonical_event.input_refs[0].record_id == ingest_event.output_refs[0].record_id
    assert semantic_policy_event.metadata["decision"]["check_point"] == "semantic_resolution.confidence"
    assert semantic_event.metadata["state"] == "rejected"
    assert review_open_event.metadata["reason"].startswith("ambiguous_mapping")
    assert review_resolved_event.metadata["decision"] == "rejected"
    assert semantic_rejected_event.metadata["task_id"] == str(result.review_task.id)
    assert final_events[-1].event_name == "semantic_assertion.rejected"

    audit_bundle = pipeline.lineage_service.export_audit_bundle(workflow_run_id="wf-trust-200")
    assert audit_bundle["event_count"] == len(final_events)
    assert audit_bundle["final_hash"] != "GENESIS"
