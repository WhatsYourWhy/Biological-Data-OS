from __future__ import annotations

from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.routes.canonical_records import list_canonical_records
from app.api.routes.ingest import create_ingest_job
from app.api.routes.semantic_assertions import list_semantic_assertions
from app.api.routes.sources import create_source, delete_source, list_sources, update_source
from app.db import Base
from app.persistence.repositories.canonical_repository import CanonicalRepository
from app.persistence.repositories.ingest_repository import IngestRepository
from app.persistence.repositories.semantic_repository import SemanticRepository
from app.persistence.repositories.source_repository import SourceRepository
from fastapi import HTTPException

from app.services.contracts import IngestRequestContract, SourcePayloadContract
from app.services.ingest_service import IngestService


def _build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def test_ingest_route_returns_envelope_validation_and_lineage_links() -> None:
    response = create_ingest_job(
        IngestRequestContract(
            media_type="application/json",
            source_metadata={"source": "lims"},
            artifact_metadata={"connector_version": "2.1.0"},
            content={"sample_id": "S-1", "analyte": "Glu", "value": "100", "unit": "mg/dl"},
            canonical_id="can-api-1",
            workflow_run_id="wf-api-1",
            batch_id="batch-api-1",
            schema_version="v1",
        ),
        service=IngestService(),
    )

    assert response.envelope["canonical_id"] == "can-api-1"
    assert response.version_metadata["contract_version"] == "v1"
    assert response.validation_outcome in {"pass", "rejected", "pass_with_warnings"}
    assert any(link.event_name == "canonical_record.created" for link in response.lineage_references)


def test_canonical_and_semantic_routes_return_version_quality_and_lineage_metadata() -> None:
    session = _build_session()
    source_repo = SourceRepository(session)
    ingest_repo = IngestRepository(session)
    canonical_repo = CanonicalRepository(session)
    semantic_repo = SemanticRepository(session)

    source = source_repo.create_source_system(name="ehr", metadata={"tier": "gold"})
    artifact = source_repo.create_raw_artifact(
        source_system_id=source.id,
        content_hash="hash-1",
        media_type="application/json",
        source_metadata={"family": "ehr"},
    )
    ingest = ingest_repo.create_ingest(
        raw_artifact_id=artifact.id,
        ingestion_batch_id="batch-1",
        schema_version="v1",
        normalized_payload={"sample_id": "S-2", "analyte": "crp", "value": 2.5, "unit": "mg/l"},
    )
    canonical = canonical_repo.create_version(
        canonical_id="can-q-1",
        ingest_id=ingest.id,
        canonical_schema_version="v1",
        canonical_payload={"sample_id": "S-2", "analyte": "crp", "value": 2.5, "unit": "mg/l"},
        quality_flags={"missing_fields": []},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
        evidence={"workflow_run_id": "wf-q-1", "transform_run_id": "transform-1"},
    )
    semantic_repo.create_assertion(
        canonical_record_id=canonical.id,
        assertion_id="assertion-q-1",
        state="canonicalized",
        asserted_value={"analyte": "crp"},
        canonicalized_value={"semantic_code": "LOINC:1988-5"},
        resolver_version="resolver-v1",
        rule_version="rules-v1",
        ontology_version="loinc-2026-01",
        evidence={"workflow_run_id": "wf-q-1"},
    )
    session.commit()

    canonical_payload = list_canonical_records(session)["records"][0]
    semantic_payload = list_semantic_assertions(session)["assertions"][0]

    assert canonical_payload.version.current == 1
    assert canonical_payload.quality_summary == {"missing_fields": []}
    assert canonical_payload.lineage_links["workflow_run_id"] == "wf-q-1"

    assert semantic_payload.assertion_version == 1
    assert semantic_payload.validation_outcome == "pass"
    assert semantic_payload.version_metadata["service_version"] == "1.0.0"
    assert semantic_payload.provenance_summary["ontology_version"] == "loinc-2026-01"


def test_sources_route_exposes_crud_and_policy_check() -> None:
    session = _build_session()

    created = create_source(
        SourcePayloadContract(name="lims", description="LIMS feed", metadata={"source": "lims"}),
        session=session,
        actor="owner",
    )

    denied = None
    try:
        update_source(
            UUID(created.id),
            SourcePayloadContract(name="lims", description="LIMS denied", metadata={"access_denied": True}),
            session=session,
            actor="owner",
        )
    except HTTPException as exc:
        denied = exc

    updated = update_source(
        UUID(created.id),
        SourcePayloadContract(name="lims", description="LIMS active", metadata={"source": "lims"}),
        session=session,
        actor="owner",
    )

    listed = list_sources(session)["sources"]
    deleted = delete_source(UUID(created.id), session=session, actor="owner")

    assert denied is not None
    assert denied.detail["code"] == "policy_denial"
    assert updated.description == "LIMS active"
    assert len(listed) == 1
    assert deleted["deleted"] is True
