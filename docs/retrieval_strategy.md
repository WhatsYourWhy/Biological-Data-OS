# Retrieval strategy and phased implementation

## Ranked retrieval use cases (highest operational value first)
1. **Record lookup**: highest request frequency and required in synchronous workflows.
2. **Cohort filtering**: enables operational reporting and downstream analysis with relational indexes.
3. **Lineage traversal**: audit and replay critical but lower request volume than direct lookup/filtering.
4. **Semantic search**: useful for fuzzy discovery, but expensive (vector infra and index freshness controls).

## Interface rollout

### Stage 1 (implemented): relational retrieval interfaces
- `lookup_record(canonical_id, actor_role)`
- `filter_cohort(state, analyte, limit, actor_role)`
- `traverse_lineage(workflow_run_id, event_prefix)`

These interfaces run on the existing SQL persistence layer and enforce policy/provenance shaping on returned entities.

### Stage 2 (gated): graph and vector retrieval
- `graph_backend` and `vector_backend` interfaces exist as optional dependencies.
- `semantic_search(query_text, limit)` is enabled only if a vector backend is configured.
- Graph traversal remains optional and should be enabled only when relational lineage traversal can no longer satisfy operational SLAs.

## Correctness requirements
- Returned canonical entities include provenance metadata.
- Returned semantic entities preserve semantic state.
- Access policy outcomes are applied before payload exposure.

## Observability requirements
- Emit retrieval quality events with latency and hit quality.
- Detect stale semantic indexes before any scale-out effort.
- Retain event records for operational dashboards and SLO monitoring.
