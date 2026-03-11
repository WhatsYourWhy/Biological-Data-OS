# Biological Data OS — Domain Models

## Scope
Canonical definition of implementation models in `app/domain/*` and persistence mirror structures in `app/persistence/models.py`.

## Model Definitions

### Source
- **Code modules:** `app/domain/source.py`, `app/persistence/repositories/source_repository.py`
- **Required fields:** `source_id`, `name`, `source_type`, `registered_at`, `status`
- **Invariants:**
  - `source_type` must match enum catalog.
  - Inactive sources cannot start new ingest runs.
- **Tests:** `tests/unit/test_domain_models.py`, `tests/integration/test_api_endpoint_contracts.py`
- **Outstanding gaps:** add formal uniqueness key docs (`name`, `source_type`).

### Ingest Run / Ingest Envelope
- **Code modules:** `app/domain/ingest.py`, `app/services/ingest_service.py`
- **Required fields:** `ingest_run_id`, `source_id`, `submitted_at`, `record_count`, `idempotency_key`
- **Invariants:**
  - `record_count >= accepted_count + rejected_count` during processing, equals at completion.
  - `idempotency_key` replay must not duplicate persisted side effects.
- **Tests:** `tests/unit/test_pipeline_idempotency_and_stress.py`, `tests/integration/test_ingest_to_canonical_flow.py`
- **Outstanding gaps:** document ingest run cancellation semantics.

### Canonical Record
- **Code modules:** `app/domain/canonical.py`, `app/persistence/repositories/canonical_repository.py`
- **Required fields:** `record_id`, `canonical_payload`, `version`, `lineage_refs`, `updated_at`
- **Invariants:**
  - `version` is strictly monotonic per `record_id`.
  - `lineage_refs` contain at least one valid upstream reference.
- **Tests:** `tests/unit/test_contract_schemas.py`, `tests/integration/test_pipeline_end_to_end.py`
- **Outstanding gaps:** define redaction model for sensitive canonical fields.

### Semantic Assertion / Artifact
- **Code modules:** `app/domain/semantic.py`, `app/services/semantic_artifact_service.py`
- **Required fields:** `artifact_id`, `subject_ref`, `assertion_type`, `assertion_state`, `dependency_refs`
- **Invariants:**
  - `assertion_state` transitions must pass trust policy.
  - Artifact staleness derives from dependency graph deltas.
- **Tests:** `tests/unit/test_semantic_artifact_dependencies.py`, `tests/unit/test_semantic_state_source_truth.py`
- **Outstanding gaps:** finalize enum expansion strategy for assertion state families.

### Review Task
- **Code modules:** `app/domain/review.py`, `app/services/review_service.py`
- **Required fields:** `review_id`, `reason_code`, `subject_ref`, `state`, `created_at`
- **Invariants:**
  - One active review per `(subject_ref, reason_code)` at a time.
  - Closed reviews are immutable except audit annotations.
- **Tests:** `tests/unit/test_review_lifecycle.py`, `tests/integration/test_ambiguity_escalation.py`
- **Outstanding gaps:** specify SLA metadata fields in model contract.

## Cross-Model Invariants
- Every externally visible model must have schema alignment in `schemas/payloads/domain/*`.
- Domain models and repository DTOs must preserve nullability and default semantics.
- Lineage and semantic dependencies must be reconstructable for replay.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** domain docs lead with Python module contracts instead of generated class diagrams.
   - **Reason:** source of truth today is code + tests, not generated model artifacts.
2. **Deviation:** review model included in core domain set.
   - **Reason:** ambiguity governance is part of normal ingestion lifecycle in this repo.
3. **Deviation:** persistence-aligned invariants explicitly included.
   - **Reason:** migration and repository tests enforce behavior at storage boundary.
