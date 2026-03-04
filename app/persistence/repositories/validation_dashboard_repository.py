from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.persistence.models import IngestModel, RawArtifactModel


class ValidationDashboardRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def outcome_distribution_by_source_family(self) -> list[dict[str, object]]:
        source_family = func.coalesce(func.json_extract(RawArtifactModel.source_metadata, "$.source_family"), "unknown")
        rows = (
            self.session.query(source_family.label("source_family"), IngestModel.validation_outcome, func.count(IngestModel.id))
            .join(RawArtifactModel, RawArtifactModel.id == IngestModel.raw_artifact_id)
            .group_by(source_family, IngestModel.validation_outcome)
            .all()
        )
        return [
            {"source_family": row[0], "validation_outcome": row[1], "count": row[2]}
            for row in rows
        ]

    def outcome_distribution_by_connector_version(self) -> list[dict[str, object]]:
        connector_version = func.coalesce(func.json_extract(RawArtifactModel.source_metadata, "$.connector_version"), "unknown")
        rows = (
            self.session.query(connector_version.label("connector_version"), IngestModel.validation_outcome, func.count(IngestModel.id))
            .join(RawArtifactModel, RawArtifactModel.id == IngestModel.raw_artifact_id)
            .group_by(connector_version, IngestModel.validation_outcome)
            .all()
        )
        return [
            {"connector_version": row[0], "validation_outcome": row[1], "count": row[2]}
            for row in rows
        ]
