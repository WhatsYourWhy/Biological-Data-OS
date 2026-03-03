from __future__ import annotations

from uuid import UUID

from app.adapters.clinical_public_adapter import ClinicalPublicAdapter
from app.services.canonicalization_service import CanonicalizationService
from app.services.lineage_service import LineageService
from app.services.semantic_resolution_service import SemanticResolutionService
from app.services.raw_store import RawStoreService
from tests.helpers.invariants import (
    assert_deterministic_precedes_probabilistic,
    assert_lineage_append_only,
    assert_raw_artifact_immutable,
    assert_semantic_state_separation,
)


def _build_canonical_record(*, marker: str = "glu"):
    adapter = ClinicalPublicAdapter()
    canonical_service = CanonicalizationService()

    raw_payload = {
        "participant_id": "SUB-ARCH",
        "marker": marker,
        "result_value": "5.2",
        "result_unit": "mg/dL",
    }
    adapted = adapter.adapt(raw_payload)
    ingest = canonical_service.ingest_from_payload(
        adapted,
        source_record_ref=UUID("33333333-3333-3333-3333-333333333333"),
        batch_id="batch-arch",
    )
    return canonical_service.canonicalize(ingest, canonical_id="can-arch-1", workflow_run_id="wf-arch-1")


def test_raw_artifacts_are_immutable_after_persist() -> None:
    store = RawStoreService()
    payload = b'{"sample_id":"S-ARCH","analyte":"glu"}'
    artifact = store.store_raw_bytes(payload, media_type="application/json")

    assert_raw_artifact_immutable(
        store=store,
        artifact=artifact,
        expected_payload=payload,
        media_type="application/json",
    )


def test_semantic_resolution_runs_deterministic_before_probabilistic() -> None:
    execution_trace: list[str] = []

    def ranked_mapper(_payload: dict[str, object]) -> list[str]:
        execution_trace.append("probabilistic")
        return ["LOINC:2345-7"]

    service = SemanticResolutionService(term_index={}, ranked_mapper=ranked_mapper)
    original = service._deterministic_candidates

    def traced_deterministic(analyte: str) -> tuple[str, ...]:
        execution_trace.append("deterministic")
        return original(analyte)

    service._deterministic_candidates = traced_deterministic  # type: ignore[method-assign]
    service.resolve(_build_canonical_record(marker="unknown"))

    assert_deterministic_precedes_probabilistic(execution_trace)


def test_semantic_state_separation_between_asserted_canonicalized_and_inferred() -> None:
    canonical = _build_canonical_record(marker="glu")

    canonicalized_service = SemanticResolutionService(term_index={"glucose": ["LOINC:2345-7"]})
    canonicalized_assertion, _ = canonicalized_service.resolve(canonical)

    inferred_service = SemanticResolutionService(term_index={}, ranked_mapper=lambda _payload: ["LOINC:2345-7"])
    inferred_assertion, _ = inferred_service.resolve(canonical)

    assert_semantic_state_separation(canonicalized_assertion)
    assert_semantic_state_separation(inferred_assertion)


def test_lineage_is_append_only() -> None:
    lineage = LineageService()

    lineage.append_event(
        "workflow_run.started",
        operation_name="pipeline.run",
        operation_version="1.0.0",
        workflow_run_id="wf-append-only",
    )
    before = lineage.list_events()

    lineage.append_event(
        "workflow_run.completed",
        operation_name="pipeline.run",
        operation_version="1.0.0",
        workflow_run_id="wf-append-only",
    )
    after = lineage.list_events()

    assert_lineage_append_only(before, after)
