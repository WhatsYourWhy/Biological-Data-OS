from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.services.canonicalization_service import CanonicalizationService
from app.services.pipeline_service import PipelineService
from app.services.retrieval_service import RetrievalService
from app.services.semantic_resolution_service import SemanticResolutionService
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.semantic_repository import SemanticRepository
from app.persistence.repositories.source_repository import SourceRepository


FIXTURE_PATH = Path("tests/fixtures/gold/pbmc_tnf_wedge.json")


def _load_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _rule_signature(rules: list[Any]) -> list[dict[str, str]]:
    return [{"name": rule.name, "version": rule.version} for rule in rules]


def _build_pipeline(fixture: dict[str, Any]) -> PipelineService:
    ontology_term_index = fixture["pinned_versions"]["ontology_snapshot"]["term_index"]
    semantic_service = SemanticResolutionService(term_index=ontology_term_index)
    return PipelineService(semantic_service=semantic_service)


def _build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def _run_wedge_flow(*, workflow_run_id: str, canonical_id: str, fixture: dict[str, Any] | None = None) -> dict[str, Any]:
    fixture = fixture or _load_fixture()
    pipeline = _build_pipeline(fixture)

    payload_bytes = json.dumps(fixture["input"]["payload"]).encode("utf-8")
    source_metadata = {
        **fixture["input"]["source_metadata"],
        "parser_name": fixture["pinned_versions"]["parser"]["name"],
        "parser_version": fixture["pinned_versions"]["parser"]["version"],
        "ontology_snapshot_id": fixture["pinned_versions"]["ontology_snapshot"]["id"],
    }

    result = pipeline.run(
        payload_bytes,
        media_type=fixture["input"]["media_type"],
        source_metadata=source_metadata,
        canonical_id=canonical_id,
        workflow_run_id=workflow_run_id,
        batch_id="batch-pbmc-tnf-001",
    )

    workflow_events = pipeline.lineage_service.list_events_for_workflow(workflow_run_id)
    workflow_event_names = [event.event_type for event in workflow_events]

    session = _build_session()
    source_repo = SourceRepository(session)
    ingest_repo = IngestRepository(session)
    canonical_repo = CanonicalRepository(session)
    semantic_repo = SemanticRepository(session)

    source = source_repo.create_source_system(name="site-17-lims")
    raw_artifact = source_repo.create_raw_artifact(
        source_system_id=source.id,
        content_hash=result.ingest_envelope.raw_artifact.content_hash,
        media_type=result.ingest_envelope.raw_artifact.media_type,
        source_metadata=source_metadata,
        evidence={
            "workflow_run_id": workflow_run_id,
            "parser_name": fixture["pinned_versions"]["parser"]["name"],
            "parser_version": fixture["pinned_versions"]["parser"]["version"],
        },
    )
    ingest = ingest_repo.create_ingest(
        raw_artifact_id=raw_artifact.id,
        ingestion_batch_id="batch-pbmc-tnf-001",
        schema_version="v1",
        normalized_payload=result.ingest_envelope.ingest_record.normalized_payload,
    )

    canonical = canonical_repo.create_version(
        canonical_id=canonical_id,
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload=result.ingest_envelope.canonical_record.canonical_payload,
        resolver_version="canonicalization-1.0.0",
        rule_version=result.ingest_envelope.canonical_record.metadata["transform_version"],
        evidence={
            "workflow_run_id": workflow_run_id,
            "transform_run_id": "canonicalization.rule_engine.run",
            "transform_run_version": 1,
            "workflow_run_version": 1,
        },
    )

    semantic_repo.create_assertion(
        canonical_record_id=canonical.id,
        state=result.semantic_assertion.state.value,
        asserted_value=result.semantic_assertion.asserted_value,
        canonicalized_value=result.semantic_assertion.canonicalized_value,
        inferred_value=result.semantic_assertion.inferred_value,
        rejected_reason=result.semantic_assertion.rejected_reason,
        resolver_version="semantic-resolution-1.0.0",
        rule_version="normalize_aliases@1.0.0",
        ontology_version=fixture["pinned_versions"]["ontology_snapshot"]["version"],
        evidence={"workflow_run_id": workflow_run_id},
    )

    session.commit()
    retrieval = RetrievalService(session)
    retrieval_result = retrieval.filter_cohort(state="rejected", analyte="tnf", actor_role="reader")

    return {
        "fixture": fixture,
        "result": result,
        "workflow_event_names": workflow_event_names,
        "retrieval_records": retrieval_result.records,
    }


def _normalized_snapshot(flow: dict[str, Any]) -> dict[str, Any]:
    result = flow["result"]
    review_task = result.review_task
    return {
        "canonical_output": result.ingest_envelope.canonical_record.canonical_payload,
        "semantic_state": result.semantic_assertion.state.value,
        "semantic_rejected_reason": result.semantic_assertion.rejected_reason,
        "review": {
            "required": review_task is not None,
            "reason": review_task.reason if review_task else None,
            "reason_codes": sorted(review_task.reason_codes if review_task else []),
        },
        "workflow_event_names": flow["workflow_event_names"],
        "retrieval": {
            "canonical_id": "<stable>",
            "semantic_state": flow["retrieval_records"][0]["semantic"]["state"],
            "ontology_version": flow["retrieval_records"][0]["lineage_node_refs"]["ontology_version"],
            "payload": flow["retrieval_records"][0]["payload"],
        },
    }


def test_pbmc_tnf_wedge_e2e_produces_expected_artifacts() -> None:
    flow = _run_wedge_flow(workflow_run_id="wf-pbmc-tnf-e2e", canonical_id="can-pbmc-tnf-001")
    fixture = flow["fixture"]
    expected = fixture["expected"]

    canonical_service = CanonicalizationService()
    semantic_service = SemanticResolutionService(term_index=fixture["pinned_versions"]["ontology_snapshot"]["term_index"])

    assert fixture["pinned_versions"]["canonical_rules"] == _rule_signature(canonical_service.rule_engine.rules)
    assert fixture["pinned_versions"]["semantic_rules"] == _rule_signature(semantic_service.rule_engine.rules)

    assert flow["result"].ingest_envelope.canonical_record.canonical_payload == expected["canonical_output"]
    assert flow["result"].semantic_assertion.state.value == expected["semantic_state"]
    assert flow["result"].semantic_assertion.rejected_reason == expected["semantic_rejected_reason"]

    assert flow["result"].review_task is not None
    assert flow["result"].review_task.reason == expected["review"]["reason"]
    assert sorted(flow["result"].review_task.reason_codes) == sorted(expected["review"]["reason_codes"])

    for event_name in expected["lineage_query"]["required_events"]:
        assert event_name in flow["workflow_event_names"]

    retrieval_record = flow["retrieval_records"][0]
    assert retrieval_record["canonical_id"] == expected["retrieval"]["lookup_canonical_id"]
    assert retrieval_record["semantic"]["state"] == expected["retrieval"]["expected_semantic_state"]
    assert retrieval_record["lineage_node_refs"]["ontology_version"] == expected["retrieval"]["expected_ontology_version"]


def test_pbmc_tnf_wedge_replay_is_deterministic_under_pinned_versions() -> None:
    first = _normalized_snapshot(_run_wedge_flow(workflow_run_id="wf-pbmc-tnf-replay-1", canonical_id="can-pbmc-tnf-replay-1"))
    second = _normalized_snapshot(_run_wedge_flow(workflow_run_id="wf-pbmc-tnf-replay-2", canonical_id="can-pbmc-tnf-replay-2"))

    assert first == second


def test_pbmc_tnf_wedge_replay_allows_only_expected_versioned_diff() -> None:
    fixture = _load_fixture()
    bumped = json.loads(json.dumps(fixture))
    bumped["pinned_versions"]["ontology_snapshot"]["id"] = "ontology.pbmc_cytokine.v2026-03-01"
    bumped["pinned_versions"]["ontology_snapshot"]["version"] = "2026-03-01"

    baseline = _normalized_snapshot(
        _run_wedge_flow(
            workflow_run_id="wf-pbmc-tnf-version-diff-1",
            canonical_id="can-pbmc-tnf-version-diff-1",
            fixture=fixture,
        )
    )
    changed = _normalized_snapshot(
        _run_wedge_flow(
            workflow_run_id="wf-pbmc-tnf-version-diff-2",
            canonical_id="can-pbmc-tnf-version-diff-2",
            fixture=bumped,
        )
    )

    assert baseline["canonical_output"] == changed["canonical_output"]
    assert baseline["semantic_state"] == changed["semantic_state"]
    assert baseline["semantic_rejected_reason"] == changed["semantic_rejected_reason"]
    assert baseline["review"] == changed["review"]
    assert baseline["workflow_event_names"] == changed["workflow_event_names"]
    assert baseline["retrieval"]["payload"] == changed["retrieval"]["payload"]
    assert baseline["retrieval"]["semantic_state"] == changed["retrieval"]["semantic_state"]
    assert baseline["retrieval"]["ontology_version"] == fixture["pinned_versions"]["ontology_snapshot"]["version"]
    assert changed["retrieval"]["ontology_version"] == bumped["pinned_versions"]["ontology_snapshot"]["version"]
