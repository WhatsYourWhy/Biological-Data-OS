from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.services.semantic_artifact_service import SemanticArtifactService


def build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def test_semantic_artifact_diff_reports_changes_and_persists_audit_artifact() -> None:
    session = build_session()
    service = SemanticArtifactService(SemanticArtifactRepository(session))

    service.register_ontology_snapshot(
        artifact_name="loinc",
        version="2026-01",
        term_mappings={"glucose": "LOINC:2345-7", "crp": "LOINC:1988-5", "lactate": "LOINC:2524-7"},
        deprecated_ids=["LOINC:old-1"],
        activation_status="active",
        compatibility_notes="baseline release",
    )
    service.register_ontology_snapshot(
        artifact_name="loinc",
        version="2026-02",
        term_mappings={"glucose": "LOINC:1111-1", "crp": "LOINC:1988-5", "lactate": ""},
        deprecated_ids=["LOINC:old-1", "LOINC:2345-7"],
        activation_status="active",
        compatibility_notes="updated glucose mapping",
    )

    report = service.generate_ontology_diff(artifact_name="loinc", base_version="2026-01", target_version="2026-02")
    session.commit()

    assert report["changed_mappings"] == [{"term": "glucose", "from": "LOINC:2345-7", "to": "LOINC:1111-1"}]
    assert report["deprecated_ids"] == ["LOINC:2345-7"]
    assert report["newly_unresolved_terms"] == ["lactate"]
    assert "diff_artifact_id" in report

