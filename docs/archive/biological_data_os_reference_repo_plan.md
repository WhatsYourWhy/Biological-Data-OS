# [Archived] Biological Data OS — Reference Repository Plan

> **Status:** Archived as superseded planning guidance.
> **Replaced by:** `docs/biological_data_os_docs_index.md`, `docs/release_checklist.md`, and `docs/doc_freshness_checklist.md`.
> **Archived on:** 2026-03-12.

---

# Original content

## Goal
Define the implementation plan for keeping this repository as the reference implementation for API, events, domain, policy, and validation behavior.

## Authoritative Module Map
- **API layer:** `app/api/*`
- **Domain layer:** `app/domain/*`
- **Service orchestration:** `app/services/*`
- **Policy/trust:** `app/policy/*`, `app/trust_plane/*`, `app/control_plane/*`
- **Persistence:** `app/persistence/*`, `migrations/*`
- **Contracts:** `schemas/*`
- **Executable expectations:** `tests/*`, selected `scripts/*`

## Implementation Workstreams

### 1) Contract Governance
- **Required outputs:** stable OpenAPI draft, route-to-schema matrix, non-placeholder route coverage.
- **Invariants:** every route maps to a schema and at least one contract test.
- **Tests/checks:** `tests/unit/test_api_route_coverage.py`, `tests/integration/test_api_endpoint_contracts.py`.
- **Gaps:** automate OpenAPI generation from route models.

### 2) Event and Schema Discipline
- **Required outputs:** event catalog + compatibility guardrails.
- **Invariants:** additive-first schema changes unless major version bump.
- **Tests/checks:** `tests/unit/test_event_contracts.py`, `scripts/lint_event_names.py`.
- **Gaps:** CI-level schema diff enforcement for PRs.

### 3) Domain + Persistence Coherence
- **Required outputs:** model docs, migration traceability, repository boundary checks.
- **Invariants:** migration history remains linear and replay-safe.
- **Tests/checks:** `tests/persistence/test_migrations.py`, `tests/architecture/test_package_boundaries.py`.
- **Gaps:** published rollback playbook per migration generation.

### 4) Trust/Policy Enforcement
- **Required outputs:** policy evaluation matrix tied to semantic and review flows.
- **Invariants:** no semantic assertion reaches "trusted" without policy pass.
- **Tests/checks:** `tests/unit/test_policy_enforcement.py`, `tests/unit/test_trust_policy_and_lineage_guards.py`.
- **Gaps:** policy simulation fixtures for larger datasets.

### 5) Validation + Goldset Regression
- **Required outputs:** validation matrix and curated gold/silver fixtures.
- **Invariants:** regression suites must detect semantic drift and parser drift.
- **Tests/checks:** `tests/integration/test_pbmc_tnf_wedge_e2e.py`, `tests/integration/test_evaluation_dataset_regressions.py`.
- **Gaps:** document fixture promotion policy from silver to gold.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** use current monorepo as reference instead of splitting by plane.
   - **Reason:** existing tests and release evidence are already integrated in one repository.
2. **Deviation:** prioritize test-enforced reference behavior over architecture generators.
   - **Reason:** toolchain is optimized around pytest and markdown evidence artifacts.
3. **Deviation:** maintain explicit docs for gaps/next actions per workstream.
   - **Reason:** release planning currently relies on visible backlog-style docs.
