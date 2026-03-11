# Biological Data OS — Event Schemas

## Scope
Authoritative event envelopes and domain payload schemas under `schemas/envelopes/events/` and `schemas/payloads/domain/*`, implemented through `app/services/event_catalog.py` and `app/services/schema_registry.py`.

## Required Envelope Fields
- `event_id` (uuid)
- `event_name` (catalog-managed string)
- `event_version` (integer)
- `occurred_at` (RFC3339 timestamp)
- `producer` (service identifier)
- `payload` (JSON object)
- `trace` object containing `correlation_id`

## Domain Event Families

### Ingest Events
- **Schema linkage:** `schemas/payloads/domain/ingest/envelope_v1.json`
- **Code modules:** `app/services/ingest_service.py`, `app/services/pipeline_service.py`
- **Invariants:**
  - Batch-level acceptance and rejection totals must reconcile to input count.
  - Validation failures include deterministic `rule_id` references.
- **Tests:**
  - `tests/unit/test_event_contracts.py`
  - `tests/integration/test_ingest_to_canonical_flow.py`
- **Outstanding gaps:**
  - Add explicit schema for partial retry events.

### Canonical Events
- **Schema linkage:** `schemas/payloads/domain/canonical/record_v1.json`
- **Code modules:** `app/services/canonicalization_service.py`, `app/domain/canonical.py`
- **Invariants:**
  - Canonical record references at least one source provenance edge.
  - Canonical projection version monotonically increases per record.
- **Tests:**
  - `tests/unit/test_contract_schemas.py`
  - `tests/integration/test_pipeline_end_to_end.py`
- **Outstanding gaps:**
  - Define event for canonical record tombstoning.

### Lineage/Reference Events
- **Schema linkage:** `schemas/payloads/domain/lineage/record_reference_v1.json`
- **Code modules:** `app/services/lineage_service.py`, `app/persistence/repositories/lineage_repository.py`
- **Invariants:**
  - Every lineage edge references persisted node ids.
  - Replay queries cannot emit forward-in-time dependencies.
- **Tests:**
  - `tests/unit/test_lineage_replay.py`
  - `tests/integration/test_replay_chain.py`
- **Outstanding gaps:**
  - Specify schema for lineage correction/backfill events.

### Semantic Assertion Events
- **Schema linkage:** `schemas/payloads/domain/semantic/assertion_v1.json`
- **Code modules:** `app/services/semantic_resolution_service.py`, `app/services/semantic_artifact_service.py`
- **Invariants:**
  - Assertion states must be policy-evaluable via `app/policy/evaluator.py`.
  - Stale artifact flags require dependency lineage references.
- **Tests:**
  - `tests/unit/test_semantic_artifact_dependencies.py`
  - `tests/integration/test_evaluation_dataset_regressions.py`
- **Outstanding gaps:**
  - Add backward-compatibility matrix for assertion enum expansion.

## Validation Expectations
- All event names pass `scripts/lint_event_names.py`.
- JSON schema compatibility changes follow `schemas/COMPATIBILITY.md`.
- Event catalog route responses must be non-placeholder and contract-complete.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** event taxonomy is domain-first instead of pipeline-stage-first.
   - **Reason:** current modules and repositories are organized around domain boundaries.
2. **Deviation:** compatibility checks are test-driven before CI-enforced schema registry gates.
   - **Reason:** existing repository has validation scripts and tests, but no external registry service.
3. **Deviation:** semantic events include policy hooks in core schema requirements.
   - **Reason:** trust-plane guarantees are required for release readiness.
