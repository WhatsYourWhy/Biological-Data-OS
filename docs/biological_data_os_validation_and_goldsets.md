# Biological Data OS — Validation and Goldsets

## Scope
Defines required validation behavior and goldset governance supporting ingestion, canonicalization, semantic resolution, and regression control.

## Validation Pipeline Requirements
- **Core modules:** `app/rules/validations.py`, `app/services/validation_pipeline.py`, `app/services/contracts.py`
- **Required validation fields:**
  - `rule_id`
  - `severity`
  - `subject_ref`
  - `outcome` (`pass|fail|warn`)
  - `observed_at`
- **Invariants:**
  - Every failed rule must include actionable message and deterministic rule id.
  - Validation outcomes are persisted and queryable for dashboards.
  - Validation matrix state must be reproducible from current rule set and fixtures.

## Gold/Silver Dataset Requirements
- **Fixture roots:** `tests/fixtures/gold/`, `tests/fixtures/silver/`
- **Required metadata per fixture set:**
  - dataset identifier
  - source provenance
  - expected canonical output hash
  - expected semantic artifact status
- **Invariants:**
  - Gold fixtures are immutable except via explicit promotion process.
  - Silver fixtures may evolve but require changelog entry for expectation updates.
- **Tests:**
  - `tests/integration/test_pbmc_tnf_wedge_e2e.py`
  - `tests/integration/test_evaluation_dataset_regressions.py`
  - `tests/persistence/test_semantic_artifact_diff.py`

## Validation Matrix Expectations
- **Docs linkage:** `docs/validation_matrix.md`
- **Checks/scripts:** `scripts/check_validation_matrix.py`
- **Invariants:**
  - Matrix rows map 1:1 to active validation rules.
  - Required product scenarios have at least one gold or silver fixture.
- **Outstanding gaps:**
  - Publish promotion protocol from silver → gold with ownership approvals.
  - Add policy-level coverage column tied to trust-plane checks.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** goldset governance is test-fixture-based rather than external dataset registry.
   - **Reason:** fixtures and regression tests are already first-class in this repository.
2. **Deviation:** validation matrix is documented + script-verified, not service-hosted.
   - **Reason:** lightweight checks align with current delivery maturity.
3. **Deviation:** semantic artifact diff checks included in validation baseline.
   - **Reason:** semantic drift detection is release-critical for this platform.
