from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_workflows() -> dict[str, list[dict[str, str]]]:
    return {"workflows": []}
