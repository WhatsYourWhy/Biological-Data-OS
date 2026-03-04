from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.models import IngestModel, RawArtifactModel, SourceSystemModel
from app.persistence.repositories.validation_dashboard_repository import ValidationDashboardRepository


def test_dashboard_distribution_queries_group_by_source_family_and_connector_version() -> None:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        source = SourceSystemModel(name="sys-a", system_metadata={})
        session.add(source)
        session.flush()

        raw1 = RawArtifactModel(
            source_system_id=source.id,
            content_hash="h1",
            media_type="application/json",
            source_metadata={"source_family": "lab", "connector_version": "1.2.0"},
            evidence={},
            event_version=1,
        )
        raw2 = RawArtifactModel(
            source_system_id=source.id,
            content_hash="h2",
            media_type="application/json",
            source_metadata={"source_family": "claims", "connector_version": "2.0.0"},
            evidence={},
            event_version=1,
        )
        session.add_all([raw1, raw2])
        session.flush()

        session.add_all(
            [
                IngestModel(raw_artifact_id=raw1.id, ingestion_batch_id="b1", schema_version="v1", normalized_payload={}, validation_outcome="pass"),
                IngestModel(raw_artifact_id=raw1.id, ingestion_batch_id="b1", schema_version="v1", normalized_payload={}, validation_outcome="rejected"),
                IngestModel(raw_artifact_id=raw2.id, ingestion_batch_id="b2", schema_version="v1", normalized_payload={}, validation_outcome="quarantined"),
            ]
        )
        session.commit()

        repo = ValidationDashboardRepository(session)
        by_family = repo.outcome_distribution_by_source_family()
        by_connector = repo.outcome_distribution_by_connector_version()

    assert {row["source_family"] for row in by_family} == {"lab", "claims"}
    assert {row["connector_version"] for row in by_connector} == {"1.2.0", "2.0.0"}
