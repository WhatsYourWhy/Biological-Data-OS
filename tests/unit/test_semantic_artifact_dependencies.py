from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.services.semantic_artifact_service import SemanticArtifactService


def build_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return Session(engine)


def test_map_dependency_rejects_unknown_object_kind() -> None:
    session = build_session()
    service = SemanticArtifactService(SemanticArtifactRepository(session))

    service.register_alias_table(
        artifact_name="lab-semantics",
        version="2026-01",
        aliases={"Glu": "glucose"},
    )

    with pytest.raises(ValueError, match="unsupported_dependency_object_kind"):
        service.map_dependency(
            artifact_type="alias_table",
            artifact_name="lab-semantics",
            version="2026-01",
            object_kind="vector_index",
            object_ref="vector:clinical-notes-v1",
        )
