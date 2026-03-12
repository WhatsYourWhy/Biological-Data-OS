# Biological Data OS — Documentation Authority Index

This page defines the current authoritative document for each major concern.

## Authority map

| Concern | Authoritative document(s) | Primary code modules | Notes |
|---|---|---|---|
| Runtime architecture and boundaries | `docs/architecture.md` | `app/main.py`, `app/api/router.py`, `app/services/runtime.py` | Source of truth for topology and trust boundaries. |
| HTTP API surface and response/error contracts | `docs/api/routes_contracts.md` | `app/api/routes/*`, `app/services/*` | Replaces older planning draft docs. |
| Retrieval service contracts (non-HTTP) | `docs/api/retrieval.md` | `app/services/retrieval_service.py` | Tracks service-level retrieval envelopes and evidence mode. |
| Event naming and envelope semantics | `docs/biological_data_os_event_schemas.md`, `docs/event_catalog.md` | `app/services/event_catalog.py`, `app/services/lineage_service.py` | Event names are linted and canonicalized at write-time. |
| Domain model required fields/invariants | `docs/biological_data_os_domain_models.md`, `docs/contracts_index.md` | `app/domain/*`, `app/services/contracts.py`, `app/persistence/models.py` | Keeps schema-level invariants aligned with runtime contracts. |
| Validation/conformance gate ownership | `docs/validation_matrix.md`, `docs/biological_data_os_validation_and_goldsets.md` | `app/services/validation_pipeline.py`, `tests/*`, `scripts/check_validation_matrix.py` | Release gate enforces ownership and verification evidence. |
| Operations and migration controls | `docs/operations/migrations.md`, `docs/runbooks/*` | `migrations/*`, `app/persistence/*`, `scripts/*` | Operational procedures and incident playbooks. |
| Release process and sign-off requirements | `docs/release_checklist.md`, `docs/doc_freshness_checklist.md`, `docs/releases/*` | `scripts/release_gate_check.py`, `docs/releases/*` | Includes mandatory documentation freshness evidence. |

## Archived/superseded docs

- `docs/archive/biological_data_os_openapi_draft.md` → replaced by `docs/api/routes_contracts.md` + `docs/api/retrieval.md`.
- `docs/archive/biological_data_os_reference_repo_plan.md` → replaced by this authority index plus release/process docs.

## Usage rule

When two docs appear to overlap, prefer the document listed in this index and archive the stale duplicate under `docs/archive/` with replacement pointers.
