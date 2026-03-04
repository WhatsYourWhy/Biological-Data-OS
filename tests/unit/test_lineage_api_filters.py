from app.api.routes.lineage import list_lineage_events
from app.services.lineage_service import LineageService


def test_list_lineage_events_applies_event_prefix_with_workflow_filter() -> None:
    lineage_service = LineageService()
    lineage_service.append_event(
        "workflow_run.started",
        operation_name="pipeline",
        operation_version="1.0.0",
        workflow_run_id="wf-api",
    )
    lineage_service.append_event(
        "workflow_run.completed",
        operation_name="pipeline",
        operation_version="1.0.0",
        workflow_run_id="wf-api",
    )

    response = list_lineage_events(
        workflow_run_id="wf-api",
        event_prefix="workflow_run.started",
        lineage_service=lineage_service,
    )

    assert [event["event_name"] for event in response["events"]] == ["workflow_run.started"]
