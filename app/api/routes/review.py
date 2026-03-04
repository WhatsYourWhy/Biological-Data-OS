from fastapi import APIRouter, Depends

from app.domain.enums import ReviewStatus
from app.services.review_service import ReviewService
from app.services.runtime import get_review_service

router = APIRouter()


@router.get("/")
def list_review_items(
    status: ReviewStatus | None = None,
    review_service: ReviewService = Depends(get_review_service),
) -> dict[str, list[dict[str, object]]]:
    tasks = [task.model_dump(mode="json") for task in review_service.list_tasks(status=status)]
    return {"reviews": tasks}


@router.get("/observability")
def review_observability(review_service: ReviewService = Depends(get_review_service)) -> dict[str, float | int]:
    return review_service.observability_metrics()
