from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EventTypeEntry:
    canonical: str
    aliases: tuple[str, ...] = ()
    deprecated_aliases: tuple[str, ...] = ()


EVENT_TYPE_CATALOG: tuple[EventTypeEntry, ...] = (
    EventTypeEntry("canonical_record.promotion_blocked"),
    EventTypeEntry("ingest.received"),
    EventTypeEntry("ingest.schema_unknown"),
    EventTypeEntry("ingest.structural_schema_validated"),
    EventTypeEntry("pipeline.duplicate_detected"),
    EventTypeEntry("raw_artifact.stored"),
    EventTypeEntry("canonical_record.created"),
    EventTypeEntry("canonical_record.replay_verified"),
    EventTypeEntry("ingest.durability_verified"),
    EventTypeEntry("ingest.duplicate_detected"),
    EventTypeEntry("ingest.parser_failed"),
    EventTypeEntry("ingest.semantic_validation_failed"),
    EventTypeEntry("ingest.structural_validation_failed"),
    EventTypeEntry("ingest.structural_validated"),
    EventTypeEntry("ingest.transport_validated"),
    EventTypeEntry("policy.ingest_access.evaluated"),
    EventTypeEntry("policy.canonical_promotion.evaluated"),
    EventTypeEntry("policy.review_resolution.evaluated"),
    EventTypeEntry("policy.semantic_resolution.evaluated"),
    EventTypeEntry("policy.workflow_mount.evaluated"),
    EventTypeEntry("review_task.opened"),
    EventTypeEntry("review_task.duplicate_detected"),
    EventTypeEntry("review_task.resolved"),
    EventTypeEntry("semantic_assertion.approved"),
    EventTypeEntry("semantic_assertion.created"),
    EventTypeEntry("semantic_assertion.escalated"),
    EventTypeEntry("semantic_assertion.observability_traced"),
    EventTypeEntry("semantic_assertion.rejected"),
    EventTypeEntry("semantic_assertion.reprocessed"),
    EventTypeEntry("semantic_assertion.resolved"),
    EventTypeEntry("workflow_run.agent_escalated"),
    EventTypeEntry("workflow_run.blocked"),
    EventTypeEntry("workflow_run.completed"),
    EventTypeEntry("workflow_run.escalation_evaluated"),
    EventTypeEntry("workflow_run.failed"),
    EventTypeEntry("workflow_run.retry_scheduled"),
    EventTypeEntry("workflow_run.started"),
    EventTypeEntry(
        "workflow_run.timeout",
        aliases=("workflow_run.timed_out",),
        deprecated_aliases=("workflow_run.timed_out",),
    ),
)

CANONICAL_EVENT_TYPES: frozenset[str] = frozenset(entry.canonical for entry in EVENT_TYPE_CATALOG)
EVENT_ALIASES_TO_CANONICAL: dict[str, str] = {
    alias: entry.canonical
    for entry in EVENT_TYPE_CATALOG
    for alias in entry.aliases
}
ALL_SUPPORTED_EVENT_TYPES: frozenset[str] = frozenset(CANONICAL_EVENT_TYPES | frozenset(EVENT_ALIASES_TO_CANONICAL))
DEPRECATED_EVENT_TYPE_ALIASES: frozenset[str] = frozenset(
    alias
    for entry in EVENT_TYPE_CATALOG
    for alias in entry.deprecated_aliases
)


def canonicalize_event_type(event_type: str) -> str:
    return EVENT_ALIASES_TO_CANONICAL.get(event_type, event_type)


def is_deprecated_event_type(event_type: str) -> bool:
    return event_type in DEPRECATED_EVENT_TYPE_ALIASES
