# Retrieval API Response Contract

## Overview

Retrieval responses expose canonical/semantic data plus traceability metadata for lineage-aware consumers.

All retrieval operations (`lookup_record`, `filter_cohort`, and `semantic_search`) return:

- `records`: list of result entities.
- `quality_event`: retrieval observability metadata (`retrieval_type`, `latency_ms`, `hit_count`, `hit_quality`, `stale_index_detected`).

## Record contract

Each returned entity includes:

- `canonical_id`
- `record_version`
- `payload` (omitted if access denied)
- `provenance`
  - `resolver_version`
  - `rule_version`
- `lineage_node_refs`
  - `source_artifact`
    - `artifact_id`
    - `content_hash`
    - `event_version`
  - `transform_run`
    - `run_id`
    - `run_version`
  - `ontology_version`
  - `workflow_run`
    - `workflow_run_id`
    - `run_version`
- `policy_outcomes`
- `warnings` (optional)

When `filter_cohort` returns semantic assertions, `semantic` is included on each record.

## Evidence-required mode

Retrieval methods support an `evidence_required` option.

- `evidence_required = false` (default): records are returned even when lineage references are partial.
- `evidence_required = true`: a record is returned only when `lineage_node_refs` is complete.

A complete lineage set requires non-null values for:

- `source_artifact.artifact_id`
- `source_artifact.content_hash`
- `source_artifact.event_version`
- `transform_run.run_id`
- `transform_run.run_version`
- `ontology_version`
- `workflow_run.workflow_run_id`
- `workflow_run.run_version`

If any required lineage value is missing, the result is excluded (`no provenance, no result`).

See also: `docs/api/routes_contracts.md` for route-level contract and error payload examples.
