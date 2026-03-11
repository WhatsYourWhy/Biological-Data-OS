# Retrieval Service Contract (non-HTTP)

## Overview

Retrieval is currently exposed through `app/services/retrieval_service.py` (service methods), not through FastAPI routes.

Supported retrieval methods:

- `lookup_record`
- `filter_cohort`
- `semantic_search`
- `traverse_lineage`

Each method returns a `RetrievalResult` containing:

- `records`: list of returned entities/events.
- `quality_event`: retrieval observability metadata (`retrieval_type`, `latency_ms`, `hit_count`, `hit_quality`, `stale_index_detected`).

## Record envelope (record-oriented methods)

Record-oriented methods (`lookup_record`, `filter_cohort`, `semantic_search`) return records that may include:

- `canonical_id`
- `record_version`
- `payload` (redacted when policy denies access)
- `provenance`
  - `resolver_version`
  - `rule_version`
- `lineage_node_refs`
  - `source_artifact.artifact_id`
  - `source_artifact.content_hash`
  - `source_artifact.event_version`
  - `transform_run.run_id`
  - `transform_run.run_version`
  - `ontology_version`
  - `workflow_run.workflow_run_id`
  - `workflow_run.run_version`
- `policy_outcomes`
- `warnings` (optional)
- `semantic` (for cohort responses when assertion data is available)

## Evidence-required mode

`lookup_record`, `filter_cohort`, and `semantic_search` support `evidence_required`:

- `false` (default): returns records even if lineage refs are incomplete.
- `true`: returns only records with complete lineage evidence fields.

Required lineage values in evidence-required mode:

- `source_artifact.artifact_id`
- `source_artifact.content_hash`
- `source_artifact.event_version`
- `transform_run.run_id`
- `transform_run.run_version`
- `ontology_version`
- `workflow_run.workflow_run_id`
- `workflow_run.run_version`

## Vector backend behavior

If `semantic_search` is called without a configured vector backend, the method returns a `not_enabled` status record with reason `semantic_search_requires_vector_backend`.

See also: `docs/api/routes_contracts.md` for HTTP-route contracts.
