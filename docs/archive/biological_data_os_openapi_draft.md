# [Archived] Biological Data OS — OpenAPI Draft (Implementation-Facing)

> **Status:** Archived as obsolete planning documentation.
> **Replaced by:** `docs/api/routes_contracts.md` (HTTP routes) and `docs/api/retrieval.md` (service-level retrieval).
> **Archived on:** 2026-03-12.

---

# Original content

## Scope
This draft defines API contracts for ingest, canonical records, lineage, review, and semantic artifacts exposed via FastAPI routes in `app/api/routes/*` and registered by `app/api/router.py`.

## Endpoints and Required Fields

### `POST /ingest`
- **Route module:** `app/api/routes/ingest.py`
- **Service path:** `app/services/ingest_service.py` → `app/services/pipeline_service.py`
- **Required request fields:**
  - `source_name` (string, non-empty)
  - `source_type` (enum aligned with `app/domain/enums.py`)
  - `records` (array, minItems=1)
  - `schema_version` (string, semver-like)
- **Required response fields:**
  - `ingest_run_id`
  - `accepted_count`
  - `rejected_count`
  - `status`
- **Invariants:**
  - Idempotency key must produce deterministic ingest run identity.
  - `accepted_count + rejected_count == len(records)`.
  - Rejected rows must emit validation outcome records.
- **Test expectations:**
  - `tests/integration/test_ingest_to_canonical_flow.py`
  - `tests/unit/test_pipeline_idempotency_and_stress.py`
  - `tests/unit/test_validation_pipeline.py`
- **Outstanding gaps:**
  - Publish explicit OpenAPI schema examples for mixed valid/invalid batches.

### `GET /canonical-records/{record_id}`
- **Route module:** `app/api/routes/canonical_records.py`
- **Service path:** `app/services/retrieval_service.py`
- **Required path/query fields:**
  - `record_id` path parameter
  - optional `as_of` timestamp for historical reconstruction
- **Required response fields:**
  - `record_id`, `canonical_payload`, `version`, `lineage_refs`
- **Invariants:**
  - Returned `version` must correspond to persisted semantic artifact dependencies.
  - If `as_of` provided, response must be time-consistent.
- **Test expectations:**
  - `tests/integration/test_api_endpoint_contracts.py`
  - `tests/unit/test_lineage_api_filters.py`
- **Outstanding gaps:**
  - Add explicit `404` contract details for tombstoned or superseded records.

### `GET /lineage`
- **Route module:** `app/api/routes/lineage.py`
- **Service path:** `app/services/lineage_service.py`, `app/services/replay_service.py`
- **Required query fields:**
  - one of `record_id`, `ingest_run_id`, or `artifact_id`
- **Required response fields:**
  - `nodes`, `edges`, `generated_at`
- **Invariants:**
  - Graph must be acyclic for a single replay chain projection.
  - Each edge must reference existing node ids.
- **Test expectations:**
  - `tests/integration/test_replay_chain.py`
  - `tests/unit/test_lineage_replay.py`
- **Outstanding gaps:**
  - Document pagination and maximum graph expansion limits.

### `POST /review`
- **Route module:** `app/api/routes/review.py`
- **Service path:** `app/services/review_service.py`, `app/services/escalation_service.py`
- **Required request fields:**
  - `reason_code`
  - `subject_ref`
  - `requested_by`
- **Required response fields:**
  - `review_id`, `state`, `created_at`
- **Invariants:**
  - Every ambiguity escalation must result in exactly one active review task.
- **Test expectations:**
  - `tests/unit/test_review_creation_on_ambiguity.py`
  - `tests/unit/test_review_lifecycle.py`
- **Outstanding gaps:**
  - Clarify conflict behavior for duplicate escalations during surge windows.

## Contract-Wide Invariants
- OpenAPI component schemas must map 1:1 with domain models in `app/domain/*`.
- All error responses use stable machine-readable `error_code` values.
- Versioned routes must not remove fields without deprecation windows.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** keep a single unversioned route namespace while payload schemas are versioned.
   - **Reason:** current router and tests are written against stable paths; schema evolution is already versioned in `schemas/payloads/*`.
2. **Deviation:** prioritize implementation-level required fields over generated examples.
   - **Reason:** repository currently enforces behavior with tests rather than code-generated SDK contracts.
3. **Deviation:** define review and lineage contracts before full OpenAPI automation.
   - **Reason:** these surfaces are covered by policy and replay tests and are release-critical.
