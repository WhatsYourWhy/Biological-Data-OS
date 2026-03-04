from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.persistence.models import RawArtifactModel, SourceSystemModel


class SourceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_source_system(self, *, name: str, description: str | None = None, metadata: dict | None = None) -> SourceSystemModel:
        source_system = SourceSystemModel(name=name, description=description, system_metadata=metadata or {})
        self.session.add(source_system)
        self.session.flush()
        return source_system

    def get_source_system(self, source_system_id: uuid.UUID) -> SourceSystemModel | None:
        return self.session.get(SourceSystemModel, source_system_id)

    def get_source_system_by_name(self, name: str) -> SourceSystemModel | None:
        return self.session.query(SourceSystemModel).filter(SourceSystemModel.name == name).one_or_none()

    def list_source_systems(self) -> list[SourceSystemModel]:
        return self.session.query(SourceSystemModel).order_by(SourceSystemModel.created_at.desc()).all()

    def update_source_system(
        self,
        source_system_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        metadata: dict | None = None,
    ) -> SourceSystemModel | None:
        source_system = self.get_source_system(source_system_id)
        if source_system is None:
            return None
        if name is not None:
            source_system.name = name
        if description is not None:
            source_system.description = description
        if metadata is not None:
            source_system.system_metadata = metadata
        self.session.flush()
        return source_system

    def delete_source_system(self, source_system_id: uuid.UUID) -> bool:
        source_system = self.get_source_system(source_system_id)
        if source_system is None:
            return False
        self.session.delete(source_system)
        self.session.flush()
        return True

    def create_raw_artifact(
        self,
        *,
        source_system_id: uuid.UUID,
        content_hash: str,
        media_type: str,
        artifact_uri: str | None = None,
        source_metadata: dict | None = None,
        evidence: dict | None = None,
        event_version: int = 1,
    ) -> RawArtifactModel:
        raw_artifact = RawArtifactModel(
            source_system_id=source_system_id,
            content_hash=content_hash,
            media_type=media_type,
            artifact_uri=artifact_uri,
            source_metadata=source_metadata or {},
            evidence=evidence or {},
            event_version=event_version,
        )
        self.session.add(raw_artifact)
        self.session.flush()
        return raw_artifact

    def get_raw_artifact(self, artifact_id: uuid.UUID) -> RawArtifactModel | None:
        return self.session.get(RawArtifactModel, artifact_id)
