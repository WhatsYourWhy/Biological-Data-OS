from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_canonical_records() -> dict[str, list[dict[str, str]]]:
    return {"records": [{"validation_outcome": "pass"}]}
