from __future__ import annotations

from sqlalchemy import create_engine
import pytest
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.lineage_repository import LineageRepository
from app.persistence.repositories.review_repository import ReviewRepository
from app.persistence.repositories.semantic_repository import SemanticRepository
from app.persistence.repositories.source_repository import SourceRepository
from app.persistence.repositories.workflow_repository import WorkflowRepository


def build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def test_lineage_repository_appends_events_without_mutating_prior_records() -> None:
    session = build_session()
    workflow_repository = WorkflowRepository(session)
    lineage_repository = LineageRepository(session)

    workflow_run = workflow_repository.create_run(workflow_run_id="wf-append-only")
    first = lineage_repository.append_event(
        workflow_run_id=workflow_run.id,
        event_name="workflow_run.started",
        operation_name="ingest",
        operation_version="1.0.0",
    )
    second = lineage_repository.append_event(
        workflow_run_id=workflow_run.id,
        event_name="workflow_run.completed",
        operation_name="ingest",
        operation_version="1.0.0",
    )

    session.commit()

    events = lineage_repository.list_for_workflow(workflow_run.id)
    assert [event.sequence_number for event in events] == [1, 2]
    assert first.id != second.id
    assert events[0].event_name == "workflow_run.started"
    assert events[1].event_name == "workflow_run.completed"


def test_workflow_repository_appends_status_versions() -> None:
    session = build_session()
    workflow_repository = WorkflowRepository(session)

    first = workflow_repository.create_run(workflow_run_id="wf-1", status="started")
    second = workflow_repository.set_status("wf-1", "completed")

    session.commit()

    assert second is not None
    assert first.id != second.id
    assert first.run_version == 1
    assert second.run_version == 2
    assert workflow_repository.get_by_workflow_id("wf-1").status == "completed"


def test_canonical_record_writes_new_version_and_preserves_old_version() -> None:
    session = build_session()
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)

    source = source_repository.create_source_system(name="lims")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="abc123",
        media_type="application/json",
    )
    ingest = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch-1",
        schema_version="v1",
        normalized_payload={"gene": "TP53"},
    )

    v1 = canonical_repository.create_version(
        canonical_id="canonical-1",
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload={"gene": "TP53", "variant": "R175H"},
        quality_flags={"missing_fields": []},
        resolver_details={"resolver": "default"},
        resolver_version="resolver-1",
        rule_version="rules-1",
        evidence={"source": "lims"},
    )
    v2 = canonical_repository.create_version(
        canonical_id="canonical-1",
        ingest_id=ingest.id,
        canonical_schema_version="v2",
        canonical_payload={"gene": "TP53", "variant": "R175H", "impact": "pathogenic"},
        quality_flags={"missing_fields": []},
        resolver_details={"resolver": "enhanced"},
        resolver_version="resolver-2",
        rule_version="rules-2",
        evidence={"source": "lims", "reviewed": True},
    )

    session.commit()

    versions = canonical_repository.list_versions("canonical-1")
    assert [record.record_version for record in versions] == [1, 2]
    assert versions[0].canonical_payload == {"gene": "TP53", "variant": "R175H"}
    assert canonical_repository.get_current("canonical-1").record_version == 2
    assert v1.id != v2.id


def test_semantic_and_review_repositories_support_append_only_versions() -> None:
    session = build_session()
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)
    semantic_repository = SemanticRepository(session)
    review_repository = ReviewRepository(session)

    source = source_repository.create_source_system(name="ehr")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="zzz",
        media_type="application/json",
    )
    ingest = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch-2",
        schema_version="v1",
        normalized_payload={"analyte": "crp"},
    )
    canonical = canonical_repository.create_version(
        canonical_id="canonical-2",
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload={"analyte": "crp"},
        resolver_version="resolver-1",
        rule_version="rules-1",
    )

    assertion_v1 = semantic_repository.create_assertion(
        canonical_record_id=canonical.id,
        state="asserted",
        asserted_value={"analyte": "crp"},
        resolver_version="resolver-1",
        rule_version="rules-1",
        ontology_version="loinc-2026-01",
    )
    assertion_v2 = semantic_repository.create_assertion(
        assertion_id=assertion_v1.assertion_id,
        canonical_record_id=canonical.id,
        state="canonicalized",
        asserted_value={"analyte": "crp"},
        canonicalized_value={"analyte": "crp", "semantic_code": "LOINC:1988-5"},
        resolver_version="resolver-2",
        rule_version="rules-2",
        ontology_version="loinc-2026-02",
    )

    task_v1 = review_repository.create_task(
        semantic_assertion_id=assertion_v2.id,
        reason="verify mapping",
    )
    task_v2 = review_repository.create_task(
        task_id=task_v1.task_id,
        semantic_assertion_id=assertion_v2.id,
        reason="verify mapping",
        status="resolved",
        resolution_note="validated",
    )

    session.commit()

    assert assertion_v1.assertion_version == 1
    assert assertion_v2.assertion_version == 2
    assert assertion_v1.id != assertion_v2.id
    assert task_v1.task_version == 1
    assert task_v2.task_version == 2
    assert task_v1.id != task_v2.id


def test_lineage_repository_rejects_mutation_operations() -> None:
    session = build_session()
    workflow_repository = WorkflowRepository(session)
    lineage_repository = LineageRepository(session)

    workflow_run = workflow_repository.create_run(workflow_run_id="wf-immutable")
    record = lineage_repository.append_event(
        workflow_run_id=workflow_run.id,
        event_name="workflow_run.started",
        operation_name="ingest",
        operation_version="1.0.0",
    )

    with pytest.raises(Exception):
        record.event_name = "workflow_run.completed"
        session.flush()

    with pytest.raises(Exception):
        lineage_repository.update_event(record.id, event_name="x")

    with pytest.raises(Exception):
        lineage_repository.delete_event(record.id)



def test_version_fields_are_enforced_on_write_paths() -> None:
    session = build_session()
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)
    semantic_repository = SemanticRepository(session)
    workflow_repository = WorkflowRepository(session)
    lineage_repository = LineageRepository(session)

    source = source_repository.create_source_system(name="enforcement")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="enforce-hash",
        media_type="application/json",
    )

    with pytest.raises(ValueError, match="schema_version_must_be_non_empty"):
        ingest_repository.create_ingest(
            raw_artifact_id=artifact.id,
            ingestion_batch_id="batch",
            schema_version="   ",
            normalized_payload={"k": "v"},
        )

    ingest = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch",
        schema_version="schema-v1",
        normalized_payload={"k": "v"},
    )

    with pytest.raises(ValueError, match="resolver_version_must_be_non_empty"):
        canonical_repository.create_version(
            canonical_id="can-enforce",
            ingest_id=ingest.id,
            canonical_schema_version="schema-v1",
            canonical_payload={"k": "v"},
            resolver_version="",
            rule_version="rule-v1",
        )

    canonical = canonical_repository.create_version(
        canonical_id="can-enforce",
        ingest_id=ingest.id,
        canonical_schema_version="schema-v1",
        canonical_payload={"k": "v"},
        resolver_version="resolver-v1",
        rule_version="rule-v1",
    )

    with pytest.raises(ValueError, match="ontology_version_must_be_non_empty"):
        semantic_repository.create_assertion(
            canonical_record_id=canonical.id,
            state="asserted",
            asserted_value={"k": "v"},
            resolver_version="resolver-v1",
            rule_version="rule-v1",
            ontology_version="",
        )

    workflow = workflow_repository.create_run(workflow_run_id="wf-enforce")
    with pytest.raises(ValueError, match="operation_version_must_be_non_empty"):
        lineage_repository.append_event(
            workflow_run_id=workflow.id,
            event_name="workflow.step",
            operation_name="ingest",
            operation_version=" ",
        )


def test_replay_across_historical_schema_rule_resolver_versions() -> None:
    session = build_session()
    source_repository = SourceRepository(session)
    ingest_repository = IngestRepository(session)
    canonical_repository = CanonicalRepository(session)
    semantic_repository = SemanticRepository(session)

    source = source_repository.create_source_system(name="compat")
    artifact = source_repository.create_raw_artifact(
        source_system_id=source.id,
        content_hash="compat-hash",
        media_type="application/json",
    )

    ingest_v1 = ingest_repository.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch-compat",
        schema_version="schema-v1",
        normalized_payload={"gene": "BRCA1"},
    )
    canonical_v1 = canonical_repository.create_version(
        canonical_id="compat-can",
        ingest_id=ingest_v1.id,
        canonical_schema_version="schema-v1",
        canonical_payload={"gene": "BRCA1"},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
    )

    semantic_v1 = semantic_repository.create_assertion(
        canonical_record_id=canonical_v1.id,
        state="asserted",
        asserted_value={"gene": "BRCA1"},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
        ontology_version="ont-v1",
    )

    canonical_v2 = canonical_repository.create_version(
        canonical_id="compat-can",
        ingest_id=ingest_v1.id,
        canonical_schema_version="schema-v2",
        canonical_payload={"gene": "BRCA1", "symbol": "BRCA1"},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
    )

    semantic_repository.create_assertion(
        assertion_id=semantic_v1.assertion_id,
        canonical_record_id=canonical_v2.id,
        state="canonicalized",
        asserted_value={"gene": "BRCA1"},
        canonicalized_value={"gene": "BRCA1", "symbol": "BRCA1"},
        resolver_version="resolver-v2",
        rule_version="rules-v2",
        ontology_version="ont-v2",
    )

    session.commit()

    canonical_versions = canonical_repository.list_versions("compat-can")
    assert [record.canonical_schema_version for record in canonical_versions] == ["schema-v1", "schema-v2"]
    assert canonical_versions[0].rule_version == "rules-v1"
    assert canonical_versions[1].rule_version == "rules-v2"

    semantic_versions = semantic_repository.list_assertions_for_canonical(canonical_v1.id)
    assert len(semantic_versions) == 1
    assert semantic_versions[0].ontology_version == "ont-v1"
