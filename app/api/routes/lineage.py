from fastapi import APIRouter, Depends, HTTPException, Query

from app.services.contracts import ErrorContract
from app.services.errors import ERROR_CODE_VALIDATION_REJECTION
from app.services.lineage_service import LineageService
from app.services.runtime import get_lineage_service

router = APIRouter()


@router.get("/")
def list_lineage_events(
    event_prefix: str | None = Query(default=None),
    workflow_run_id: str | None = Query(default=None),
    record_type: str | None = Query(default=None),
    record_id: str | None = Query(default=None),
    lineage_service: LineageService = Depends(get_lineage_service),
) -> dict[str, list[dict[str, object]]]:
    if workflow_run_id:
        events = lineage_service.list_events_for_workflow(workflow_run_id)
    elif record_type and record_id:
        events = lineage_service.list_events_for_entity(record_type=record_type, record_id=record_id)
    elif record_type or record_id:
        raise HTTPException(
            status_code=400,
            detail=ErrorContract(
                code=ERROR_CODE_VALIDATION_REJECTION,
                message="lineage query parameters are invalid",
                reason_code="record_type_and_record_id_required_together",
                details={"route": "/lineage/"},
            ).model_dump(mode="json"),
        )
    else:
        events = lineage_service.list_events(event_prefix=event_prefix)

    if event_prefix and (workflow_run_id or (record_type and record_id)):
        events = [event for event in events if event.event_name.startswith(event_prefix)]

    return {"events": [event.model_dump(mode="json") for event in events]}


@router.get("/audit-export/{workflow_run_id}")
def export_workflow_audit(
    workflow_run_id: str,
    lineage_service: LineageService = Depends(get_lineage_service),
) -> dict[str, object]:
    return lineage_service.export_audit_bundle(workflow_run_id=workflow_run_id)
