from __future__ import annotations

import os
from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.persistence.repositories.runtime_state_repository import InMemoryReviewRuntimeRepository
from app.services.ingest_service import IngestService
from app.services.lineage_service import LineageService
from app.services.observability_service import ObservabilityService
from app.services.pipeline_service import PipelineService
from app.services.raw_store import FileSystemObjectStorage, InMemoryObjectStorage, RawStoreService
from app.services.review_service import ReviewService


class RuntimeContainer:
    def __init__(self) -> None:
        backend = os.getenv("RAW_STORE_BACKEND", "memory").strip().lower()
        if backend == "filesystem":
            base_path = os.getenv("RAW_STORE_PATH", ".runtime/raw_store")
            object_storage = FileSystemObjectStorage(base_path)
        else:
            object_storage = InMemoryObjectStorage()

        self.raw_store = RawStoreService(storage=object_storage)
        self.observability_service = ObservabilityService()
        self.review_runtime_repository = InMemoryReviewRuntimeRepository()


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


def get_lineage_service(session: Session = Depends(get_request_session)) -> LineageService:
    return LineageService(session=session)


def get_review_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageService = Depends(get_lineage_service),
) -> ReviewService:
    return ReviewService(
        lineage_service=lineage_service,
        observability_service=container.observability_service,
        runtime_repository=container.review_runtime_repository,
    )


def get_ingest_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageService = Depends(get_lineage_service),
) -> IngestService:
    return IngestService(
        raw_store=container.raw_store,
        lineage_service=lineage_service,
        observability_service=container.observability_service,
    )


def get_pipeline_service(
    container: RuntimeContainer = Depends(get_runtime_container),
    lineage_service: LineageService = Depends(get_lineage_service),
    review_service: ReviewService = Depends(get_review_service),
) -> PipelineService:
    return PipelineService(
        lineage_service=lineage_service,
        review_service=review_service,
        observability_service=container.observability_service,
    )
