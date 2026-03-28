from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.persistence.repositories.validation_dashboard_repository import ValidationDashboardRepository
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.persistence.repositories.workflow_repository import WorkflowRepository
from app.services.contracts import WorkflowRunsListContract
from app.services.pipeline_service import PipelineService
from app.services.runtime import get_pipeline_service
from app.services.workflow_service import WorkflowService

router = APIRouter()


@router.get("/")
def list_workflows(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_session),
) -> WorkflowRunsListContract:
    service = WorkflowService(WorkflowRepository(session))
    return service.list_workflows(status=status, limit=limit, offset=offset)


@router.get("/validation/outcomes/by-source-family")
def validation_outcomes_by_source_family(session: Session = Depends(get_session)) -> dict[str, list[dict[str, object]]]:
    repo = ValidationDashboardRepository(session)
    return {"rows": repo.outcome_distribution_by_source_family()}


@router.get("/validation/outcomes/by-connector-version")
def validation_outcomes_by_connector_version(session: Session = Depends(get_session)) -> dict[str, list[dict[str, object]]]:
    repo = ValidationDashboardRepository(session)
    return {"rows": repo.outcome_distribution_by_connector_version()}


@router.get("/semantic/staleness/by-object-kind")
def semantic_staleness_by_object_kind(session: Session = Depends(get_session)) -> dict[str, list[dict[str, object]]]:
    repo = SemanticArtifactRepository(session)
    return {"rows": repo.dependency_staleness_by_object_kind()}


@router.get("/observability")
def workflow_observability(pipeline_service: PipelineService = Depends(get_pipeline_service)) -> dict[str, float | int]:
    return pipeline_service.observability_metrics()
