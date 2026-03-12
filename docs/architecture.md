# Biological Data OS Architecture Contracts

## Runtime architecture (authoritative)

Biological Data OS currently runs as a **single FastAPI process** with SQLAlchemy persistence and dependency-injected services.

- App entrypoint: `app/main.py`
- Router composition: `app/api/router.py`
- Runtime/service wiring: `app/services/runtime.py`
- Persistence models/repositories: `app/persistence/*`
- Schema migrations: `migrations/versions/*`

## Active API surface

Mounted route groups:

- `/health`, `/ready`
- `/sources`
- `/ingest`
- `/canonical-records`
- `/semantic-artifacts`
- `/semantic-assertions`
- `/review`
- `/lineage` (includes `/lineage/audit-export/{workflow_run_id}`)
- `/workflows` (includes observability/validation/staleness endpoints)

See `docs/api/routes_contracts.md` for route-level response and error contracts.

## Workflow and trust boundaries

1. `POST /ingest/` runs validation, policy checks, canonicalization, semantic resolution, and lineage emission.
2. Semantic outcomes are represented by `SemanticAssertionContract` state transitions.
3. Review transitions are policy-gated and lineage-emitting.
4. Lineage history is queryable via `/lineage/` and exportable via `/lineage/audit-export/{workflow_run_id}`.

## Contract model anchors

### Canonical record contract
`CanonicalRecordContract` requires:
- `canonical_id`
- `ingest_record_ref`
- `canonical_payload` with minimum keys: `sample_id`, `analyte`, `value`, `unit`

### Semantic assertion contract
`SemanticAssertionContract` requires:
- `canonical_record_ref`
- `state` in `{asserted, canonicalized, inferred, rejected, blocked}`
- `asserted_value` preserved as source truth
- State-specific fields:
  - `canonicalized` -> `canonicalized_value.semantic_code`
  - `inferred` -> `inferred_value`
  - `rejected` / `blocked` -> `rejected_reason`

### Lineage event envelope
`LineageEvent` requires:
- `event_name`
- `operation_name`, `operation_version`, `workflow_run_id`
- optional `metadata`, `input_refs`, `output_refs`

## Observability and reporting

- Architecture health report: `python scripts/architecture_health_report.py` -> `docs/reports/architecture_health_latest.*`
- Weekly health rollup: `python scripts/weekly_health_report.py` -> `docs/reports/weekly_health_latest.*`
- Stability scorecard: `python scripts/stability_scorecard.py` -> `docs/reports/stability_scorecard_latest.*`
