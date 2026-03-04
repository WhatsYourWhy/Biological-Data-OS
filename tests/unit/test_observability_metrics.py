from __future__ import annotations

import json
import time

import pytest

from app.services.ingest_service import IngestService
from app.services.pipeline_service import PipelineService


def test_pipeline_observability_captures_ambiguity_and_escalation() -> None:
    pipeline = PipelineService()

    pipeline.run(
        json.dumps({"sample_id": "S-1", "subject_id": "P-1", "analyte": "crp", "value": 8.2, "unit": "mg/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-obs", "submission_impacting": True},
        canonical_id="can-obs-1",
        workflow_run_id="wf-obs-1",
        batch_id="batch-obs",
    )

    metrics = pipeline.observability_metrics()
    assert metrics["ingest_total"] == 1
    assert metrics["ingest_durability_verified"] == 1
    assert metrics["ambiguity_rejections"] == 1
    assert metrics["agent_escalations"] == 1


def test_ingest_parser_failures_are_tracked() -> None:
    ingest = IngestService(parser=lambda _payload, _media_type: (_ for _ in ()).throw(ValueError("bad parser")))

    with pytest.raises(Exception):
        ingest.ingest(
            b"{}",
            media_type="application/json",
            source_metadata={"source": "lab-obs"},
            canonical_id="can-obs-2",
            workflow_run_id="wf-obs-2",
            batch_id="batch-obs",
        )

    metrics = ingest.observability_service.metrics()
    assert metrics["ingest_total"] == 1
    assert metrics["parser_failures"] == 1


def test_pipeline_timeout_and_retries_are_recorded() -> None:
    pipeline = PipelineService()

    original_resolve = pipeline.semantic_service.resolve

    def slow_resolve(_record, source_metadata=None):
        time.sleep(0.05)
        return original_resolve(_record, source_metadata=source_metadata)

    pipeline.semantic_service.resolve = slow_resolve  # type: ignore[method-assign]

    with pytest.raises(TimeoutError):
        pipeline.run(
            json.dumps({"sample_id": "S-3", "subject_id": "P-3", "analyte": "glucose", "value": 4.2, "unit": "mg/l"}).encode(),
            media_type="application/json",
            source_metadata={"source": "lab-obs"},
            canonical_id="can-obs-3",
            workflow_run_id="wf-obs-3",
            batch_id="batch-obs",
            max_retries=1,
            semantic_timeout_seconds=0.001,
        )

    metrics = pipeline.observability_metrics()
    assert metrics["workflow_total"] == 1
    assert metrics["workflow_retries"] == 1
    assert metrics["workflow_timeouts"] == 2
