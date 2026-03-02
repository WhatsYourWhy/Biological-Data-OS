from app.services.ingest_service import IngestService
from app.services.lineage_service import LineageService
from app.services.raw_store import RawStoreService


def test_replay_chain_links_canonical_to_raw_and_transform_metadata() -> None:
    lineage_service = LineageService()
    ingest_service = IngestService(
        raw_store=RawStoreService(),
        lineage_service=lineage_service,
    )

    envelope = ingest_service.ingest(
        b'{"sample_id":"S-01","analyte":"Glu","value":100,"unit":"mg/dL"}',
        media_type="application/json",
        source_metadata={"source_system": "lims", "source_record_id": "S-01"},
        canonical_id="can-replay-1",
        workflow_run_id="wf-replay-1",
        batch_id="batch-replay-1",
    )

    events = lineage_service.list_events()
    event_names = [event.event_name for event in events]

    assert "raw_artifact.stored" in event_names
    assert "ingest.received" in event_names
    assert "canonical_record.created" in event_names
    assert "canonical_record.replay_verified" in event_names

    raw_event = next(event for event in events if event.event_name == "raw_artifact.stored")
    canonical_event = next(event for event in events if event.event_name == "canonical_record.created")
    replay_event = next(event for event in events if event.event_name == "canonical_record.replay_verified")

    assert raw_event.metadata["content_hash"] == envelope.raw_artifact.content_hash
    assert envelope.canonical_record.metadata["rule_execution"]
    assert envelope.canonical_record.metadata["input_artifact_hash"] == envelope.raw_artifact.content_hash
    assert envelope.canonical_record.metadata["transform_function_id"] == "canonicalization.rule_engine.run"
    assert envelope.canonical_record.metadata["transform_version"]
    assert envelope.canonical_record.metadata["runtime_context"]
    assert envelope.canonical_record.metadata["replay_verification"]["matched"] is True
    assert canonical_event.metadata["transform_metadata"]["rule_execution"]
    assert canonical_event.operation_version == envelope.canonical_record.operation_version
    assert replay_event.metadata["matched"] is True
