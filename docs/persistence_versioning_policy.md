# Persistence schema and version compatibility policy

## Authoritative persisted entities
The baseline migration (`0001_initial_persistence_schema`) defines these core persistence entities as the source of truth:

- `raw_artifacts`
- `ingests`
- `canonical_records`
- `semantic_assertions`
- `review_tasks`
- `lineage_records`
- `workflow_runs`

## Required version fields
Version metadata is required so records can be replayed and interpreted correctly:

- **Event version**: `event_version` exists on all core entities.
- **Canonical schema version**: `canonical_records.canonical_schema_version`.
- **Rule/resolver versions**:
  - `canonical_records.rule_version`
  - `canonical_records.resolver_version`
  - `semantic_assertions.rule_version`
  - `semantic_assertions.resolver_version`
- **Ontology version**: `semantic_assertions.ontology_version`.

## Append-only versioning semantics
Canonical and derived records are append-only and must not be updated in place:

- `canonical_records` use `(canonical_id, record_version)`.
- `semantic_assertions` use `(assertion_id, assertion_version)`.
- `review_tasks` use `(task_id, task_version)`.
- `workflow_runs` use `(workflow_run_id, run_version)`; status transitions append a new version.
- `lineage_records` remain append-only by `(workflow_run_id, sequence_number)`.

Repository APIs enforce this by creating new rows for every new state/version.

## Compatibility expectations
### Backward compatible changes
These are considered non-breaking when introduced in a new migration:

- Adding nullable columns.
- Adding new tables.
- Adding new indexes/constraints that do not invalidate existing data.
- Expanding accepted enum/string value sets at the application layer.

### Breaking changes
These require a major schema version bump and explicit migration plan:

- Dropping columns/tables used by current readers.
- Renaming columns without compatibility shims.
- Tightening nullability or constraints in ways existing data violates.
- Changing semantics of version fields (`record_version`, `event_version`, etc.).

## Version bump policy
- **Patch migration**: metadata-only/index-only change with no reader/writer contract impact.
- **Minor migration**: additive schema evolution (new nullable columns, new tables).
- **Major migration**: incompatible change requiring coordinated reader/writer rollout.

For each migration, document:
1. compatibility class (patch/minor/major),
2. reader compatibility window,
3. rollback behavior (`downgrade`).
