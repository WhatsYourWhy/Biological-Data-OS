from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_lineage_events() -> dict[str, list[dict[str, str]]]:
    return {"events": []}
