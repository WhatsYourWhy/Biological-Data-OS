from fastapi import APIRouter

from app.domain.enums import ReviewStatus
from app.services.runtime import review_service

router = APIRouter()


@router.get("/")
def list_review_items(status: ReviewStatus | None = None) -> dict[str, list[dict[str, object]]]:
    tasks = [task.model_dump(mode="json") for task in review_service.list_tasks(status=status)]
    return {"reviews": tasks}


@router.get("/observability")
def review_observability() -> dict[str, float | int]:
    return review_service.observability_metrics()
