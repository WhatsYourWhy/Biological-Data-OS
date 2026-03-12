from __future__ import annotations

import json
import time

import pytest
from concurrent.futures import ThreadPoolExecutor

from app.services.ingest_service import IngestService
from app.services.pipeline_service import PipelineJob, PipelineService


def _payload(analyte: str = "glucose") -> bytes:
    return json.dumps(
        {
            "sample_id": "S-load",
            "subject_id": "P-load",
            "analyte": analyte,
            "value": 6.2,
            "unit": "mg/l",
        }
    ).encode("utf-8")


def test_ingest_idempotency_key_deduplicates_concurrent_burst() -> None:
    ingest = IngestService()

    def _submit(index: int):
        return ingest.ingest(
            _payload(),
            media_type="application/json",
            source_metadata={"source": "lab-stress", "idempotency_key": "ingest-key-1"},
            canonical_id="can-stress-1",
            workflow_run_id=f"wf-ingest-burst-{index}",
            batch_id="batch-stress",
        )

    with ThreadPoolExecutor(max_workers=12) as pool:
        envelopes = list(pool.map(_submit, range(30)))

    canonical_ids = {envelope.canonical_record.id for envelope in envelopes}
    ingest_ids = {envelope.ingest_record.id for envelope in envelopes}
    assert len(canonical_ids) == 1
    assert len(ingest_ids) == 1

    events = ingest.lineage_service.list_events()
    assert sum(1 for event in events if event.event_name == "canonical_record.created") == 1
    assert sum(1 for event in events if event.event_name == "ingest.duplicate_detected") >= 1


def test_pipeline_idempotency_prevents_duplicate_semantic_and_review_side_effects() -> None:
    pipeline = PipelineService()

    first = pipeline.run(
        _payload("crp"),
        media_type="application/json",
        source_metadata={"source": "lab-a", "idempotency_key": "wf-idem-1", "submission_impacting": True},
        canonical_id="can-idem-1",
        workflow_run_id="wf-idem-1",
        batch_id="batch-idem",
    )
    second = pipeline.run(
        _payload("crp"),
        media_type="application/json",
        source_metadata={"source": "lab-a", "idempotency_key": "wf-idem-1", "submission_impacting": True},
        canonical_id="can-idem-1",
        workflow_run_id="wf-idem-1-rerun",
        batch_id="batch-idem",
    )

    assert first.semantic_assertion.id == second.semantic_assertion.id
    assert first.review_task is not None and second.review_task is not None
    assert first.review_task.id == second.review_task.id

    events = pipeline.lineage_service.list_events()
    assert sum(1 for event in events if event.event_name == "semantic_assertion.created") == 1
    assert sum(1 for event in events if event.event_name == "review_task.opened") == 1
    assert sum(1 for event in events if event.event_name == "pipeline.duplicate_detected") == 1


def test_workflow_timeout_retry_lineage_attempts_are_consistent() -> None:
    pipeline = PipelineService()
    original_resolve = pipeline.semantic_service.resolve
    attempts = {"count": 0}

    def flaky_resolve(record, source_metadata=None):
        attempts["count"] += 1
        if attempts["count"] == 1:
            time.sleep(0.05)
        return original_resolve(record, source_metadata=source_metadata)

    pipeline.semantic_service.resolve = flaky_resolve  # type: ignore[method-assign]

    result = pipeline.run(
        _payload("glucose"),
        media_type="application/json",
        source_metadata={"source": "lab-timeout", "workflow_idempotency_key": "wf-timeout-key"},
        canonical_id="can-timeout-1",
        workflow_run_id="wf-timeout-1",
        batch_id="batch-timeout",
        max_retries=1,
        semantic_timeout_seconds=0.001,
    )

    assert result.review_task is None
    events = pipeline.lineage_service.list_events_for_workflow("wf-timeout-1")
    timeout_events = [event for event in events if event.event_name == "workflow_run.timeout"]
    retry_events = [event for event in events if event.event_name == "workflow_run.retry_scheduled"]
    semantic_events = [event for event in events if event.event_name == "semantic_assertion.created"]
    assert len(timeout_events) == 1
    assert len(retry_events) == 1
    assert len(semantic_events) == 1
    assert semantic_events[0].metadata["attempt"] == 2


def test_escalation_surge_stress_opens_one_review_per_workflow() -> None:
    pipeline = PipelineService()
    jobs = [
        PipelineJob(
            payload=_payload("crp"),
            media_type="application/json",
            source_metadata={"source": "lab-surge", "submission_impacting": True, "idempotency_key": f"surge-{idx}"},
            canonical_id=f"can-surge-{idx}",
            workflow_run_id=f"wf-surge-{idx}",
            batch_id="batch-surge",
        )
        for idx in range(25)
    ]

    results = pipeline.run_batch(jobs, max_workers=8)

    review_ids = {result.review_task.id for result in results if result.review_task is not None}
    assert len(review_ids) == 25

    events = pipeline.lineage_service.list_events()
    assert sum(1 for event in events if event.event_name == "review_task.opened") == 25
    assert sum(1 for event in events if event.event_name == "semantic_assertion.created") == 25


def test_workflow_timeout_retry_exhaustion_avoids_semantic_side_effects() -> None:
    pipeline = PipelineService()

    def always_slow_resolve(record, source_metadata=None):
        time.sleep(0.05)
        return original_resolve(record, source_metadata=source_metadata)

    original_resolve = pipeline.semantic_service.resolve
    pipeline.semantic_service.resolve = always_slow_resolve  # type: ignore[method-assign]

    try:
        with pytest.raises(TimeoutError, match="semantic_resolution_timeout"):
            pipeline.run(
                _payload("glucose"),
                media_type="application/json",
                source_metadata={"source": "lab-timeout", "workflow_idempotency_key": "wf-timeout-exhausted"},
                canonical_id="can-timeout-exhausted",
                workflow_run_id="wf-timeout-exhausted",
                batch_id="batch-timeout",
                max_retries=1,
                semantic_timeout_seconds=0.001,
            )
    finally:
        pipeline.semantic_service.resolve = original_resolve  # type: ignore[method-assign]

    events = pipeline.lineage_service.list_events_for_workflow("wf-timeout-exhausted")
    assert sum(1 for event in events if event.event_name == "workflow_run.timeout") == 2
    assert sum(1 for event in events if event.event_name == "workflow_run.retry_scheduled") == 1
    assert sum(1 for event in events if event.event_name == "semantic_assertion.created") == 0
    assert sum(1 for event in events if event.event_name == "review_task.opened") == 0


def test_retry_success_lineage_contains_single_ingest_and_terminal_state() -> None:
    pipeline = PipelineService()
    original_resolve = pipeline.semantic_service.resolve
    attempts = {"count": 0}

    def slow_then_fast(record, source_metadata=None):
        attempts["count"] += 1
        if attempts["count"] == 1:
            time.sleep(0.05)
        return original_resolve(record, source_metadata=source_metadata)

    pipeline.semantic_service.resolve = slow_then_fast  # type: ignore[method-assign]
    try:
        pipeline.run(
            _payload("glucose"),
            media_type="application/json",
            source_metadata={"source": "lab-timeout", "workflow_idempotency_key": "wf-timeout-lineage"},
            canonical_id="can-timeout-lineage",
            workflow_run_id="wf-timeout-lineage",
            batch_id="batch-timeout",
            max_retries=1,
            semantic_timeout_seconds=0.001,
        )
    finally:
        pipeline.semantic_service.resolve = original_resolve  # type: ignore[method-assign]

    events = pipeline.lineage_service.list_events_for_workflow("wf-timeout-lineage")
    names = [event.event_name for event in events]
    assert names.count("workflow_run.started") == 1
    assert names.count("canonical_record.created") == 1
    assert names.count("workflow_run.timeout") == 1
    assert names.count("workflow_run.retry_scheduled") == 1
    assert names.count("semantic_assertion.created") == 1
    assert names.count("workflow_run.completed") == 1
