from __future__ import annotations

from collections.abc import Iterable

CRITICAL_LINEAGE_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "canonical_record.created",
        "semantic_assertion.created",
        "semantic_assertion.rejected",
        "semantic_assertion.approved",
        "semantic_assertion.resolved",
        "semantic_assertion.reprocessed",
        "semantic_assertion.escalated",
        "review_task.opened",
        "review_task.duplicate_detected",
        "review_task.resolved",
        "workflow_run.started",
        "workflow_run.completed",
        "workflow_run.failed",
        "workflow_run.blocked",
        "workflow_run.escalation_evaluated",
        "ingest.durability_verified",
        "workflow_run.agent_escalated",
        "workflow_run.retry_scheduled",
        "workflow_run.timeout",
        "semantic_assertion.observability_traced",
    }
)


REQUIRED_EVENTS_BY_ACTION: dict[str, frozenset[str]] = {
    "ingest": frozenset({"workflow_run.started", "canonical_record.created", "workflow_run.completed"}),
    "pipeline.semantic_resolution": frozenset(
        {"policy.semantic_resolution.evaluated", "semantic_assertion.created", "workflow_run.escalation_evaluated"}
    ),
    "pipeline.blocked": frozenset({"workflow_run.blocked"}),
    "review.open_task": frozenset({"review_task.opened"}),
    "review.open_task_duplicate": frozenset({"review_task.duplicate_detected"}),
    "review.approve_task": frozenset({"policy.review_resolution.evaluated", "review_task.resolved", "semantic_assertion.approved"}),
    "review.resolve_task": frozenset({"policy.review_resolution.evaluated", "review_task.resolved", "semantic_assertion.resolved"}),
    "review.reject_task": frozenset({"policy.review_resolution.evaluated", "review_task.resolved", "semantic_assertion.rejected"}),
    "review.escalate_task": frozenset({"policy.review_resolution.evaluated", "review_task.resolved", "semantic_assertion.escalated"}),
    "replay.reprocess": frozenset({"semantic_assertion.reprocessed"}),
}


def validate_required_events(action: str, observed_events: Iterable[str]) -> list[str]:
    required = REQUIRED_EVENTS_BY_ACTION.get(action, frozenset())
    seen = set(observed_events)
    return sorted(required - seen)
