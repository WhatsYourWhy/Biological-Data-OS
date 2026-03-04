# Biological Data OS Architecture Contracts

## API surface
The HTTP API exposes domain-oriented route groups with plural, kebab-case naming:

- `/ingest`
- `/canonical-records`
- `/semantic-assertions`
- `/review`
- `/lineage`
- `/workflows`
- `/sources`

Lineage additionally exposes `/lineage/audit-export/{workflow_run_id}` for workflow-level audit bundle export.

## Contract models
### Canonical record contract
`CanonicalRecordContract` requires:
- `canonical_id`
- `ingest_record_ref`
- `canonical_payload` containing at minimum: `sample_id`, `analyte`, `value`, `unit`

### Semantic assertion contract
`SemanticAssertionContract` requires:
- `canonical_record_ref`
- `state` in `{asserted, canonicalized, inferred, rejected, blocked}`
- `asserted_value` always preserved as source truth
- State-specific required fields:
  - `canonicalized` -> `canonicalized_value.semantic_code`
  - `inferred` -> `inferred_value`
  - `rejected` / `blocked` -> `rejected_reason`

### Event envelope schema
`LineageEvent` acts as the event envelope and requires:
- `event_name`
- `operation_name`, `operation_version`, `workflow_run_id`
- optional `metadata`
- optional `input_refs` / `output_refs`

Envelope provenance is auto-populated from operation fields.

## Semantic state handling rule
Semantic resolution preserves `asserted_value` unchanged across all transitions (`asserted`, `canonicalized`, `inferred`, `rejected`, `blocked`). Derived fields (`canonicalized_value`, `inferred_value`) augment state without replacing source truth.


## Architecture health reporting
- Periodic architecture health reports are generated via `python scripts/architecture_health_report.py`.
- CI runs the report weekly using `.github/workflows/architecture-health-report.yml` and publishes the markdown/json artifacts.
- Latest outputs are written to `docs/reports/architecture_health_latest.md` and `docs/reports/architecture_health_latest.json`.
