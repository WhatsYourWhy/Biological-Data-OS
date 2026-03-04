from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_semantic_assertions() -> dict[str, list[dict[str, str]]]:
    return {"assertions": [{"validation_outcome": "pass"}]}
