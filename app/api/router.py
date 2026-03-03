from fastapi import APIRouter

from app.api.routes import (
    canonical_records,
    health,
    ingest,
    lineage,
    review,
    semantic_artifacts,
    semantic_assertions,
    sources,
    workflows,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(sources.router, prefix="/sources", tags=["sources"])
api_router.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
api_router.include_router(
    canonical_records.router,
    prefix="/canonical-records",
    tags=["canonical-records"],
)
api_router.include_router(
    semantic_artifacts.router,
    prefix="/semantic-artifacts",
    tags=["semantic-artifacts"],
)
api_router.include_router(
    semantic_assertions.router,
    prefix="/semantic-assertions",
    tags=["semantic-assertions"],
)
api_router.include_router(review.router, prefix="/review", tags=["review"])
api_router.include_router(lineage.router, prefix="/lineage", tags=["lineage"])
api_router.include_router(workflows.router, prefix="/workflows", tags=["workflows"])
