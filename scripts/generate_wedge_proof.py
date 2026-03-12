from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.semantic_repository import SemanticRepository
from app.persistence.repositories.source_repository import SourceRepository
from app.services.pipeline_service import PipelineService
from app.services.retrieval_service import RetrievalService
from app.services.semantic_resolution_service import SemanticResolutionService

FIXTURE_PATH = Path("tests/fixtures/gold/pbmc_tnf_wedge.json")
OUTPUT_DIR = Path("docs/releases/v0.1.3/wedge-proof")


def _load_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _build_pipeline(fixture: dict[str, Any]) -> PipelineService:
    ontology_term_index = fixture["pinned_versions"]["ontology_snapshot"]["term_index"]
    semantic_service = SemanticResolutionService(term_index=ontology_term_index)
    return PipelineService(semantic_service=semantic_service)


def _build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def _run_wedge_flow(*, fixture: dict[str, Any], workflow_run_id: str, canonical_id: str) -> dict[str, Any]:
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
    lineage_records = [
        {
            "event_name": event.event_type,
            "sequence_number": idx + 1,
            "operation_name": getattr(event, "operation_name", None),
            "metadata": event.metadata,
        }
        for idx, event in enumerate(workflow_events)
    ]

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
    retrieval_result = retrieval.filter_cohort(state="rejected", analyte="tnf", actor_role="reader", evidence_required=True)

    return {"result": result, "lineage": lineage_records, "retrieval": retrieval_result.records}


def _stable_lineage(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"event_name": row["event_name"], "sequence_number": row["sequence_number"]} for row in records]


def _stable_retrieval(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stable: list[dict[str, Any]] = []
    for row in records:
        stable.append(
            {
                "payload": row.get("payload"),
                "semantic_state": (row.get("semantic") or {}).get("state"),
                "ontology_version": (row.get("lineage_node_refs") or {}).get("ontology_version"),
                "transform_run": ((row.get("lineage_node_refs") or {}).get("transform_run") or {}).get("run_id"),
            }
        )
    return stable


def _to_stable_replay_snapshot(flow: dict[str, Any]) -> dict[str, Any]:
    result = flow["result"]
    review_task = result.review_task
    return {
        "canonical": result.ingest_envelope.canonical_record.canonical_payload,
        "semantic": {"state": result.semantic_assertion.state.value, "rejected_reason": result.semantic_assertion.rejected_reason},
        "review": {"reason": review_task.reason if review_task else None, "reason_codes": sorted(review_task.reason_codes if review_task else [])},
        "lineage": _stable_lineage(flow["lineage"]),
        "retrieval": _stable_retrieval(flow["retrieval"]),
    }


def _sha256_json(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def main() -> None:
    fixture = _load_fixture()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    run_one = _run_wedge_flow(fixture=fixture, workflow_run_id="wf-pbmc-tnf-proof-1", canonical_id="can-pbmc-tnf-proof-1")
    run_two = _run_wedge_flow(fixture=fixture, workflow_run_id="wf-pbmc-tnf-proof-2", canonical_id="can-pbmc-tnf-proof-2")

    snapshot_one = _to_stable_replay_snapshot(run_one)
    snapshot_two = _to_stable_replay_snapshot(run_two)

    (OUTPUT_DIR / "canonical_objects.json").write_text(
        json.dumps({"canonical_record": run_one["result"].ingest_envelope.canonical_record.canonical_payload, "pinned_versions": fixture["pinned_versions"]}, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )

    review_task = run_one["result"].review_task
    (OUTPUT_DIR / "semantic_assertions_review_tasks.json").write_text(
        json.dumps(
            {
                "semantic_assertion": {
                    "state": run_one["result"].semantic_assertion.state.value,
                    "asserted_value": run_one["result"].semantic_assertion.asserted_value,
                    "canonicalized_value": run_one["result"].semantic_assertion.canonicalized_value,
                    "inferred_value": run_one["result"].semantic_assertion.inferred_value,
                    "rejected_reason": run_one["result"].semantic_assertion.rejected_reason,
                },
                "review_task": {
                    "status": review_task.status.value if review_task else None,
                    "reason": review_task.reason if review_task else None,
                    "reason_codes": sorted(review_task.reason_codes if review_task else []),
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    (OUTPUT_DIR / "lineage_query_output.json").write_text(json.dumps({"records": run_one["lineage"]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUTPUT_DIR / "retrieval_response_with_evidence_links.json").write_text(json.dumps({"records": run_one["retrieval"]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUTPUT_DIR / "replay_determinism.json").write_text(
        json.dumps(
            {
                "replay_proof": {
                    "snapshot_one_sha256": _sha256_json(snapshot_one),
                    "snapshot_two_sha256": _sha256_json(snapshot_two),
                    "identical": snapshot_one == snapshot_two,
                }
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
