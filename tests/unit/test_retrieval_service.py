from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.models import SemanticAssertionModel
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.lineage_repository import LineageRepository
from app.persistence.repositories.semantic_repository import SemanticRepository
from app.persistence.repositories.source_repository import SourceRepository
from app.persistence.repositories.workflow_repository import WorkflowRepository
from app.services.retrieval_service import RetrievalObservability, RetrievalService


class StaticVectorBackend:
    def __init__(self, canonical_ids: list[str]) -> None:
        self.canonical_ids = canonical_ids

    def semantic_search(self, *, query_text: str, limit: int) -> list[str]:
        return self.canonical_ids[:limit]


def build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def seed_data(session: Session) -> str:
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)
    semantic_repository = SemanticRepository(session)

    source = source_repository.create_source_system(name="retrieval-lims")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="hash-1",
        media_type="application/json",
    )
    ingest = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch-r1",
        schema_version="v1",
        normalized_payload={"analyte": "crp"},
    )
    canonical = canonical_repository.create_version(
        canonical_id="canonical-r1",
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload={"analyte": "crp", "value": 2.5},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
        evidence={"source": "retrieval-lims"},
        policy_outcomes=[{"actor": "restricted_user", "allowed": False, "reason": "restricted"}],
    )
    semantic_repository.create_assertion(
        canonical_record_id=canonical.id,
        state="canonicalized",
        asserted_value={"analyte": "crp"},
        canonicalized_value={"code": "LOINC:1988-5"},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
        ontology_version="loinc-2026-01",
    )

    session.commit()
    return str(canonical.id)


def test_lookup_record_enforces_policy_and_preserves_provenance() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session)

    denied = service.lookup_record(canonical_id="canonical-r1", actor_role="restricted_user")
    assert denied.records[0]["access"] == "denied"
    assert "payload" not in denied.records[0]

    allowed = service.lookup_record(canonical_id="canonical-r1", actor_role="reader")
    assert allowed.records[0]["provenance"]["resolver_version"] == "resolver-v1"
    assert allowed.records[0]["payload"]["analyte"] == "crp"


def test_filter_cohort_preserves_semantic_state() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session)

    result = service.filter_cohort(state="canonicalized", analyte="crp", actor_role="reader")

    assert len(result.records) == 1
    assert result.records[0]["semantic"]["state"] == "canonicalized"
    assert result.records[0]["semantic"]["canonicalized_value"] == {"code": "LOINC:1988-5"}


def test_traverse_lineage_returns_ordered_events() -> None:
    session = build_session()
    workflow_repository = WorkflowRepository(session)
    lineage_repository = LineageRepository(session)

    workflow_run = workflow_repository.create_run(workflow_run_id="wf-retrieval")
    lineage_repository.append_event(
        workflow_run_id=workflow_run.id,
        event_name="workflow_run.started",
        operation_name="pipeline",
        operation_version="1.0.0",
    )
    lineage_repository.append_event(
        workflow_run_id=workflow_run.id,
        event_name="workflow_run.completed",
        operation_name="pipeline",
        operation_version="1.0.0",
    )
    session.commit()

    service = RetrievalService(session)
    result = service.traverse_lineage(workflow_run_id="wf-retrieval")
    assert [record["sequence_number"] for record in result.records] == [1, 2]


def test_observability_captures_latency_hit_quality_and_stale_index() -> None:
    session = build_session()
    seed_data(session)
    observability = RetrievalObservability()
    service = RetrievalService(session, observability=observability, max_index_staleness=timedelta(minutes=5))

    session.query(SemanticAssertionModel).update(
        {SemanticAssertionModel.updated_at: datetime.now(UTC) - timedelta(hours=1)},
        synchronize_session=False,
    )
    session.commit()

    service.lookup_record(canonical_id="canonical-r1", actor_role="reader")
    event = observability.list_events()[-1]

    assert event.retrieval_type == "record_lookup"
    assert event.latency_ms >= 0
    assert event.hit_quality == 1.0
    assert event.stale_index_detected is True


def test_semantic_search_honors_actor_role_for_policy_redaction() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session, vector_backend=StaticVectorBackend(["canonical-r1"]))

    denied = service.semantic_search(query_text="crp", actor_role="restricted_user")
    assert denied.records[0]["access"] == "denied"
    assert "payload" not in denied.records[0]

    allowed = service.semantic_search(query_text="crp", actor_role="reader")
    assert allowed.records[0]["payload"]["analyte"] == "crp"
