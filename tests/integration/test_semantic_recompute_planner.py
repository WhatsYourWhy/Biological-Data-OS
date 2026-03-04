from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.persistence.repositories.source_repository import SourceRepository
from app.services.recompute_planner_service import RecomputePlannerService
from app.services.retrieval_service import RetrievalService
from app.services.semantic_artifact_service import SemanticArtifactService


def build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def seed_canonical(session: Session, *, canonical_id: str) -> None:
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)

    source = source_repository.create_source_system(name="semantic-impact-lims")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="semantic-impact-hash",
        media_type="application/json",
    )
    ingest = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="semantic-impact-batch",
        schema_version="v1",
        normalized_payload={"analyte": "crp"},
    )
    canonical_repository.create_version(
        canonical_id=canonical_id,
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload={"analyte": "crp", "value": 2.1},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
    )


def _assert_affected_object_detection_for_semantic_update(*, artifact_type: str, object_key: str) -> None:
    session = build_session()
    repository = SemanticArtifactRepository(session)
    artifact_service = SemanticArtifactService(repository)
    planner = RecomputePlannerService(repository)
    seed_canonical(session, canonical_id="canonical-semantic-1")

    register = getattr(artifact_service, f"register_{object_key}")
    register(
        artifact_name="lab-semantics",
        version="2026-01",
        **({"aliases": {"Glu": "glucose"}} if object_key == "alias_table" else {"mappings": {"GLU": "LOINC:2345-7"}}),
    )
    register(
        artifact_name="lab-semantics",
        version="2026-02",
        **({"aliases": {"Glu": "blood_glucose"}} if object_key == "alias_table" else {"mappings": {"GLU": "LOINC:1111-1"}}),
    )

    artifact_service.map_dependency(
        artifact_type=artifact_type,
        artifact_name="lab-semantics",
        version="2026-01",
        object_kind="canonical_object",
        object_ref="canonical-semantic-1",
        object_version="v1",
        owner_canonical_id="canonical-semantic-1",
    )
    artifact_service.map_dependency(
        artifact_type=artifact_type,
        artifact_name="lab-semantics",
        version="2026-01",
        object_kind="derived_asset",
        object_ref="feature-store:lab-panel-v1",
        object_version="2026-01-15",
        owner_canonical_id="canonical-semantic-1",
        input_refs=[
            {"kind": "canonical_object", "ref": "canonical-semantic-1", "version": "v1"},
            {"kind": "semantic_artifact", "ref": "lab-semantics", "version": "2026-01"},
        ],
    )
    artifact_service.map_dependency(
        artifact_type=artifact_type,
        artifact_name="lab-semantics",
        version="2026-01",
        object_kind="model_training_snapshot",
        object_ref="risk-model:v3-training",
        object_version="snapshot-001",
        owner_canonical_id="canonical-semantic-1",
    )

    plan = planner.plan_for_semantic_version_change(
        artifact_type=artifact_type,
        artifact_name="lab-semantics",
        previous_version="2026-01",
        new_version="2026-02",
    )
    session.commit()

    assert {(obj["object_kind"], obj["object_ref"]) for obj in plan["affected_objects"]} == {
        ("canonical_object", "canonical-semantic-1"),
        ("derived_asset", "feature-store:lab-panel-v1"),
        ("model_training_snapshot", "risk-model:v3-training"),
    }
    assert {(job["job_type"], job["object_ref"]) for job in plan["recompute_jobs"]} == {
        ("recompute_derived_asset", "feature-store:lab-panel-v1"),
        ("retrain_model_snapshot", "risk-model:v3-training"),
    }
    stale_statuses = {
        (obj["object_kind"], obj["object_ref"]): obj["status"]
        for obj in plan["affected_objects"]
    }
    assert stale_statuses[("derived_asset", "feature-store:lab-panel-v1")] == "stale"
    assert stale_statuses[("model_training_snapshot", "risk-model:v3-training")] == "stale"
    assert stale_statuses[("canonical_object", "canonical-semantic-1")] == "fresh"
    derived_object = [obj for obj in plan["affected_objects"] if obj["object_kind"] == "derived_asset"][0]
    assert len(derived_object["input_refs"]) == 2

    assert {job["priority"] for job in plan["recompute_jobs"]} == {"high", "medium"}
    assert len(plan["queued_jobs"]) == 2
    assert {job["status"] for job in plan["queued_jobs"]} == {"queued"}

    retrieval = RetrievalService(session)
    lookup = retrieval.lookup_record(canonical_id="canonical-semantic-1")
    assert lookup.records[0]["warnings"][0]["type"] == "stale_derived_asset"
    assert lookup.records[0]["warnings"][0]["object_ref"] == "feature-store:lab-panel-v1"
    assert "semantic_artifact_version_changed" in lookup.records[0]["warnings"][0]["reason"]


def test_alias_updates_detect_affected_objects_and_emit_recompute_jobs() -> None:
    _assert_affected_object_detection_for_semantic_update(artifact_type="alias_table", object_key="alias_table")


def test_crosswalk_updates_detect_affected_objects_and_emit_recompute_jobs() -> None:
    _assert_affected_object_detection_for_semantic_update(artifact_type="crosswalk_table", object_key="crosswalk_table")


def test_upstream_version_change_marks_assets_stale_and_queues_jobs() -> None:
    session = build_session()
    repository = SemanticArtifactRepository(session)
    artifact_service = SemanticArtifactService(repository)
    planner = RecomputePlannerService(repository)

    artifact_service.register_alias_table(
        artifact_name="lab-semantics",
        version="2026-01",
        aliases={"Glu": "glucose"},
    )
    artifact_service.map_dependency(
        artifact_type="alias_table",
        artifact_name="lab-semantics",
        version="2026-01",
        object_kind="derived_asset",
        object_ref="feature-store:lab-panel-v1",
    )

    plan = planner.plan_for_upstream_version_change(
        change_domain="rule",
        previous_version="rules-v1",
        new_version="rules-v2",
    )

    assert plan["stale_count"] == 1
    assert plan["recompute_jobs"][0]["reason"] == "upstream_rule_version_changed:rules-v1->rules-v2"
