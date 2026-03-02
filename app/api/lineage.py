from fastapi import APIRouter, Query

from app.services.runtime import lineage_service

router = APIRouter()


@router.get("/")
def list_lineage_events(event_prefix: str | None = Query(default=None)) -> dict[str, list[dict[str, object]]]:
    events = [event.model_dump(mode="json") for event in lineage_service.list_events(event_prefix=event_prefix)]
    return {"events": events}
