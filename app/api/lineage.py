"""Compatibility wrapper for lineage handlers."""

from app.api.routes.lineage import export_workflow_audit, list_lineage_events

__all__ = ["list_lineage_events", "export_workflow_audit"]
