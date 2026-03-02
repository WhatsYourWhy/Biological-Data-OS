from __future__ import annotations

import json

from app.services.pipeline_service import PipelineJob, PipelineService
from app.services.raw_store import InMemoryObjectStorage, RawStoreService


def _payload(analyte: str, idx: int) -> bytes:
    return json.dumps(
        {
            "sample_id": f"S-{idx}",
            "subject_id": f"P-{idx}",
            "analyte": analyte,
            "value": 1.23,
            "unit": "mg/l",
        }
    ).encode("utf-8")


def test_run_batch_keeps_order_and_lineage_integrity() -> None:
    service = PipelineService()
    jobs = [
        PipelineJob(
            payload=_payload("glucose", idx),
            media_type="application/json",
            source_metadata={"source": "batch-test"},
            canonical_id=f"can-{idx}",
            workflow_run_id=f"wf-{idx}",
            batch_id="batch-1",
        )
        for idx in range(8)
    ]

    results = service.run_batch(jobs, max_workers=4)

    assert len(results) == len(jobs)
    assert [result.ingest_envelope.canonical_record.canonical_id for result in results] == [f"can-{idx}" for idx in range(8)]

    for workflow_id in [f"wf-{idx}" for idx in range(8)]:
        workflow_events = [event for event in service.lineage_service.list_events() if event.workflow_run_id == workflow_id]
        assert workflow_events
        assert all("causation_id" in event.metadata for event in workflow_events)


def test_raw_store_deduplicates_identical_payloads() -> None:
    storage = InMemoryObjectStorage()
    raw_store = RawStoreService(storage=storage)
    payload = _payload("glucose", 1)

    artifact_one = raw_store.store_raw_bytes(payload, media_type="application/json", source_metadata={"source": "a"})
    artifact_two = raw_store.store_raw_bytes(payload, media_type="application/json", source_metadata={"source": "b"})

    assert artifact_one.id == artifact_two.id
    assert len(storage._objects) == 1
