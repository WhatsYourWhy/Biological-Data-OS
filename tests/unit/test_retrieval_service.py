from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.models import CanonicalRecordModel, SemanticAssertionModel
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
        evidence={
            "source": "retrieval-lims",
            "transform_run_id": "transform-run-1",
            "transform_run_version": 1,
            "workflow_run_id": "workflow-run-1",
            "workflow_run_version": 7,
        },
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
    assert denied.records[0]["provenance"]["resolver_version"] == "resolver-v1"
    assert denied.records[0]["provenance"]["rule_version"] == "rules-v1"

    allowed = service.lookup_record(canonical_id="canonical-r1", actor_role="reader")
    assert allowed.records[0]["provenance"]["resolver_version"] == "resolver-v1"
    assert allowed.records[0]["payload"]["analyte"] == "crp"



def test_lookup_record_includes_lineage_node_references() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session)

    result = service.lookup_record(canonical_id="canonical-r1", actor_role="reader")

    lineage_refs = result.records[0]["lineage_node_refs"]
    assert lineage_refs["source_artifact"]["content_hash"] == "hash-1"
    assert lineage_refs["source_artifact"]["event_version"] == 1
    assert lineage_refs["transform_run"] == {"run_id": "transform-run-1", "run_version": 1}
    assert lineage_refs["ontology_version"] == "loinc-2026-01"
    assert lineage_refs["workflow_run"] == {"workflow_run_id": "workflow-run-1", "run_version": 7}


def test_evidence_required_mode_filters_records_without_complete_provenance() -> None:
    session = build_session()
    canonical_record_id = seed_data(session)
    first_version = session.get(CanonicalRecordModel, canonical_record_id)
    assert first_version is not None

    canonical_repository = CanonicalRepository(session)
    canonical_repository.create_version(
        canonical_id="canonical-r1",
        ingest_id=first_version.ingest_id,
        canonical_schema_version="v2",
        canonical_payload={"analyte": "crp", "value": 4.5},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
        evidence={"source": "retrieval-lims"},
    )
    session.commit()

    service = RetrievalService(session, vector_backend=StaticVectorBackend(["canonical-r1"]))
    non_enforced = service.semantic_search(query_text="crp", actor_role="reader")
    enforced = service.semantic_search(query_text="crp", actor_role="reader", evidence_required=True)

    assert len(non_enforced.records) == 1
    assert non_enforced.records[0]["record_version"] == 2
    assert enforced.records == []


def test_filter_cohort_preserves_semantic_state() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session)

    result = service.filter_cohort(state="canonicalized", analyte="crp", actor_role="reader")

    assert len(result.records) == 1
    assert result.records[0]["semantic"]["state"] == "canonicalized"
    assert result.records[0]["semantic"]["canonicalized_value"] == {"code": "LOINC:1988-5"}


def test_filter_cohort_returns_latest_versions_only() -> None:
    session = build_session()
    canonical_record_id = seed_data(session)

    canonical_repository = CanonicalRepository(session)
    semantic_repository = SemanticRepository(session)

    first_version = session.get(CanonicalRecordModel, canonical_record_id)
    assert first_version is not None

    latest_canonical = canonical_repository.create_version(
        canonical_id="canonical-r1",
        ingest_id=first_version.ingest_id,
        canonical_schema_version="v2",
        canonical_payload={"analyte": "crp", "value": 3.1},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
        evidence={
            "source": "retrieval-lims",
            "transform_run_id": "transform-run-1",
            "transform_run_version": 1,
            "workflow_run_id": "workflow-run-1",
            "workflow_run_version": 7,
        },
    )

    original_assertion = session.query(SemanticAssertionModel).one()
    semantic_repository.create_assertion(
        canonical_record_id=latest_canonical.id,
        assertion_id=original_assertion.assertion_id,
        state="inferred",
        asserted_value={"analyte": "crp"},
        canonicalized_value={"code": "LOINC:1988-5"},
        inferred_value={"severity": "high"},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
        ontology_version="loinc-2026-02",
    )
    session.commit()

    service = RetrievalService(session)
    result = service.filter_cohort(analyte="crp", actor_role="reader")

    assert len(result.records) == 1
    assert result.records[0]["record_version"] == 2
    assert result.records[0]["payload"]["value"] == 3.1
    assert result.records[0]["semantic"]["assertion_version"] == 2
    assert result.records[0]["semantic"]["state"] == "inferred"


def test_filter_cohort_enforces_assertion_policy() -> None:
    session = build_session()
    seed_data(session)
    assertion = session.query(SemanticAssertionModel).one()
    assertion.evidence = {
        **assertion.evidence,
        "policy_outcomes": [{"actor": "reader", "allowed": False, "reason": "semantic_restricted"}],
    }
    session.commit()

    service = RetrievalService(session)
    restricted_result = service.filter_cohort(state="canonicalized", analyte="crp", actor_role="reader")

    assert restricted_result.records[0]["semantic"]["access"] == "denied"
    assert "asserted_value" not in restricted_result.records[0]["semantic"]

    allowed_result = service.filter_cohort(state="canonicalized", analyte="crp", actor_role="analyst")
    assert allowed_result.records[0]["semantic"]["state"] == "canonicalized"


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


def test_traverse_lineage_scopes_to_latest_workflow_run_version() -> None:
    session = build_session()
    workflow_repository = WorkflowRepository(session)
    lineage_repository = LineageRepository(session)

    first_run = workflow_repository.create_run(workflow_run_id="wf-retrieval")
    lineage_repository.append_event(
        workflow_run_id=first_run.id,
        event_name="workflow_run.started",
        operation_name="pipeline",
        operation_version="1.0.0",
    )
    lineage_repository.append_event(
        workflow_run_id=first_run.id,
        event_name="workflow_run.completed",
        operation_name="pipeline",
        operation_version="1.0.0",
    )
    second_run = workflow_repository.set_status("wf-retrieval", "started")
    assert second_run is not None
    lineage_repository.append_event(
        workflow_run_id=second_run.id,
        event_name="workflow_run.restarted",
        operation_name="pipeline",
        operation_version="1.0.1",
    )
    session.commit()

    service = RetrievalService(session)
    result = service.traverse_lineage(workflow_run_id="wf-retrieval")

    assert [record["sequence_number"] for record in result.records] == [1]
    assert [record["event_name"] for record in result.records] == ["workflow_run.restarted"]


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


def test_is_index_stale_handles_timezone_aware_timestamps() -> None:
    class _ScalarResult:
        def __init__(self, value):
            self._value = value

        def scalar_one_or_none(self):
            return self._value

    class _SessionStub:
        def __init__(self, value):
            self._value = value

        def execute(self, _statement):
            return _ScalarResult(self._value)

    aware_now = datetime.now(timezone(timedelta(hours=-5)))
    service = RetrievalService(
        _SessionStub(aware_now),
        max_index_staleness=timedelta(minutes=30),
    )

    assert service._is_index_stale() is False


def test_semantic_search_honors_actor_role_for_policy_redaction() -> None:
    session = build_session()
    seed_data(session)
    service = RetrievalService(session, vector_backend=StaticVectorBackend(["canonical-r1"]))

    denied = service.semantic_search(query_text="crp", actor_role="restricted_user")
    assert denied.records[0]["access"] == "denied"
    assert "payload" not in denied.records[0]

    allowed = service.semantic_search(query_text="crp", actor_role="reader")
    assert allowed.records[0]["payload"]["analyte"] == "crp"


def test_semantic_search_returns_latest_canonical_version_only() -> None:
    session = build_session()
    canonical_record_id = seed_data(session)
    first_version = session.get(CanonicalRecordModel, canonical_record_id)
    assert first_version is not None

    canonical_repository = CanonicalRepository(session)
    canonical_repository.create_version(
        canonical_id="canonical-r1",
        ingest_id=first_version.ingest_id,
        canonical_schema_version="v2",
        canonical_payload={"analyte": "crp", "value": 4.2},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
        evidence={
            "source": "retrieval-lims",
            "transform_run_id": "transform-run-1",
            "transform_run_version": 1,
            "workflow_run_id": "workflow-run-1",
            "workflow_run_version": 7,
        },
    )
    session.commit()

    service = RetrievalService(session, vector_backend=StaticVectorBackend(["canonical-r1"]))
    result = service.semantic_search(query_text="crp", actor_role="reader")

    assert len(result.records) == 1
    assert result.records[0]["record_version"] == 2
    assert result.records[0]["payload"]["value"] == 4.2

