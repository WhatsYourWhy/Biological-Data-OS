from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.lineage_repository import LineageRepository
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
    assert versions[0].is_current is False
    assert versions[1].is_current is True
    assert v1.id != v2.id
