# Event Catalog

This document defines the canonical lineage event catalog and aliases used during migration.

## Event envelope contract

All lineage events MUST use the base envelope in `schemas/envelopes/events/base_v1.json` with required fields:

- `event_id`
- `event_type`
- `schema_version`
- `tenant_id`
- `correlation_id`
- `causation_id`
- `actor`
- `occurred_at`
- `recorded_at`
- `payload`

## Canonical event types

- canonical_record.created
- canonical_record.replay_verified
- ingest.durability_verified
- ingest.duplicate_detected
- ingest.parser_failed
- ingest.semantic_validation_failed
- ingest.structural_validation_failed
- ingest.structural_validated
- ingest.transport_validated
- policy.ingest_access.evaluated
- policy.review_resolution.evaluated
- policy.semantic_resolution.evaluated
- policy.workflow_mount.evaluated
- review_task.opened
- review_task.resolved
- semantic_assertion.approved
- semantic_assertion.created
- semantic_assertion.escalated
- semantic_assertion.observability_traced
- semantic_assertion.rejected
- semantic_assertion.reprocessed
- semantic_assertion.resolved
- workflow_run.agent_escalated
- workflow_run.blocked
- workflow_run.completed
- workflow_run.escalation_evaluated
- workflow_run.failed
- workflow_run.retry_scheduled
- workflow_run.started
- workflow_run.timeout

## Migration aliases

- `workflow_run.timed_out` -> `workflow_run.timeout`

## Deprecations

- `workflow_run.timed_out` is deprecated and accepted only as an alias during migration.
