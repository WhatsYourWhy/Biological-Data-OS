from __future__ import annotations

import os
from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.persistence.repositories.runtime_state_repository import (
    InMemoryReviewRuntimeRepository,
    PersistentReviewRuntimeRepository,
    ReviewRuntimeRepository,
)
from app.services.ingest_service import IngestService
from app.services.interfaces import ArtifactRegistry, CanonicalizationContract, LineageContract, SemanticResolutionContract
from app.services.lineage_service import LineageService
from app.services.observability_service import ObservabilityService
from app.services.pipeline_service import PipelineService
from app.services.raw_store import FileSystemObjectStorage, InMemoryObjectStorage, RawStoreService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService
from app.services.canonicalization_service import CanonicalizationService


class RuntimeContainer:
    def __init__(self) -> None:
        backend = os.getenv("RAW_STORE_BACKEND", "memory").strip().lower()
        if backend == "filesystem":
            base_path = os.getenv("RAW_STORE_PATH", ".runtime/raw_store")
            object_storage = FileSystemObjectStorage(base_path)
        else:
            object_storage = InMemoryObjectStorage()

        self.artifact_registry: ArtifactRegistry = RawStoreService(storage=object_storage)
        self.canonicalization: CanonicalizationContract = CanonicalizationService()
        self.semantic_resolution: SemanticResolutionContract = SemanticResolutionService()
        self.observability_service = ObservabilityService()
        self.review_runtime_repository_mode = os.getenv("REVIEW_RUNTIME_REPOSITORY", "memory").strip().lower()
        self.review_runtime_repository = InMemoryReviewRuntimeRepository()

    def create_review_runtime_repository(self, *, session: Session | None = None) -> ReviewRuntimeRepository:
        if self.review_runtime_repository_mode == "persistent":
            if session is None:
                raise ValueError("session is required for REVIEW_RUNTIME_REPOSITORY=persistent")
            return PersistentReviewRuntimeRepository(session=session)
        return self.review_runtime_repository


def create_runtime_container() -> RuntimeContainer:
    return RuntimeContainer()


def get_runtime_container(request: Request) -> RuntimeContainer:
    return request.app.state.runtime_container


def get_request_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    finally:
        session.close()


def get_lineage_service(session: Session = Depends(get_request_session)) -> LineageContract:
    return LineageService(session=session)


def get_review_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageContract = Depends(get_lineage_service),
    session: Session = Depends(get_request_session),
) -> ReviewService:
    return ReviewService(
        lineage_service=lineage_service,
        observability_service=container.observability_service,
        runtime_repository=container.create_review_runtime_repository(session=session),
    )


def get_ingest_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageContract = Depends(get_lineage_service),
) -> IngestService:
    return IngestService(
        raw_store=container.artifact_registry,
        canonicalization_service=container.canonicalization,
        lineage_service=lineage_service,
        observability_service=container.observability_service,
    )


def get_pipeline_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageContract = Depends(get_lineage_service),
    review_service: ReviewService = Depends(get_review_service),
    ingest_service: IngestService = Depends(get_ingest_service),
) -> PipelineService:
    return PipelineService(
        ingest_service=ingest_service,
        semantic_service=container.semantic_resolution,
        lineage_service=lineage_service,
        review_service=review_service,
        observability_service=container.observability_service,
    )
