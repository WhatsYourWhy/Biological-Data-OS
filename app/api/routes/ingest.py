from fastapi import APIRouter

router = APIRouter()


@router.post("/")
def create_ingest_job() -> dict[str, str]:
    return {"status": "queued"}
