from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_sources() -> dict[str, list[dict[str, str]]]:
    return {"sources": []}
