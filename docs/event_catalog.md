# Event Catalog

This document defines the canonical lineage event catalog and migration policy for aliases/deprecations.

## Required event envelope fields

All emitted lineage events conform to `schemas/events/base_envelope_v1.json` and must include:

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

The runtime enforcement path is `LineageService.append_event` + `LineageEvent` validation.

## Canonical event catalog (`v1`)

- `canonical_record.promotion_blocked`
- `canonical_record.created`
- `canonical_record.replay_verified`
- `ingest.received`
- `ingest.schema_unknown`
- `ingest.structural_schema_validated`
- `ingest.durability_verified`
- `ingest.duplicate_detected`
- `ingest.parser_failed`
- `ingest.semantic_validation_failed`
- `ingest.structural_validation_failed`
- `ingest.structural_validated`
- `ingest.transport_validated`
- `pipeline.duplicate_detected`
- `policy.ingest_access.evaluated`
- `policy.canonical_promotion.evaluated`
- `policy.review_resolution.evaluated`
- `policy.semantic_resolution.evaluated`
- `policy.workflow_mount.evaluated`
- `raw_artifact.stored`
- `review_task.opened`
- `review_task.resolved`
- `semantic_assertion.approved`
- `semantic_assertion.created`
- `semantic_assertion.escalated`
- `semantic_assertion.observability_traced`
- `semantic_assertion.rejected`
- `semantic_assertion.reprocessed`
- `semantic_assertion.resolved`
- `workflow_run.agent_escalated`
- `workflow_run.blocked`
- `workflow_run.completed`
- `workflow_run.escalation_evaluated`
- `workflow_run.failed`
- `workflow_run.retry_scheduled`
- `workflow_run.started`
- `workflow_run.timeout`

## Alias and deprecation rules

- Alias mapping is canonicalized at ingest time via `canonicalize_event_type`.
- Producers should emit canonical names only.
- Deprecated aliases remain accepted short-term for backward compatibility and must be tracked in metadata.

Current alias/deprecation set:

- `workflow_run.timed_out` → `workflow_run.timeout` (deprecated alias)

## Migration notes

1. Existing producers emitting `workflow_run.timed_out` continue to be accepted.
2. The emitted event is canonicalized to `workflow_run.timeout`.
3. Metadata carries `event_type_alias` and `event_type_deprecated=true` when a deprecated alias is used.
4. Contract and lint checks should fail CI for newly introduced non-catalog names.
