from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_review_items() -> dict[str, list[dict[str, str]]]:
    return {"reviews": []}
