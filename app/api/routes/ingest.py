from fastapi import APIRouter

from app.domain.enums import ValidationOutcome

router = APIRouter()


@router.post("/")
def create_ingest_job() -> dict[str, str]:
    return {"status": "queued", "validation_outcome": ValidationOutcome.PASS.value}
