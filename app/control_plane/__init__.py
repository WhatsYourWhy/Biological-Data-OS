"""Control-plane boundary definitions for workflows and orchestration."""

CONTROL_PLANE_MODULES = (
    "app.services.pipeline_service",
    "app.api.routes.workflows",
    "app.agents",
    "app.control_plane.tool_governance",
)
