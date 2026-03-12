# Validation and Architecture Conformance Matrix

This is the authoritative validation/conformance page for release gates. It maps critical v2/v3 requirements to implementation owners and executable verification evidence.

## Status legend
- `VERIFIED` — requirement is owned by concrete modules and covered by executable tests/checks.
- `DEVIATION_ACCEPTED` — requirement intentionally diverges from spec and is tracked in `docs/decisions/` with migration impact.

## Conformance matrix

| Requirement ID | Critical architecture requirement (v2/v3) | Implementation owner(s) | Verification owner(s) | Status | Notes / decision |
|---|---|---|---|---|---|
| V2-SEM-001 | Semantic states support `asserted`, `canonicalized`, `inferred`, and `rejected/blocked` with state-specific fields while preserving `asserted_value` as source truth. | `app/domain/enums.py`; `app/domain/semantic.py`; `app/services/semantic_resolution_service.py`; `app/services/contracts.py` | `tests/unit/test_domain_models.py`; `tests/unit/test_semantic_state_source_truth.py`; `tests/unit/test_contract_schemas.py` | VERIFIED | Contract and runtime behavior align with architecture semantics for state transitions. |
| V2-LIN-001 | Required lineage events are emitted for ingest and semantic flows (`workflow_run.started`, `canonical_record.created`, `semantic_assertion.created`, terminal events). | `app/services/ingest_service.py`; `app/services/pipeline_service.py`; `app/services/lineage_policy.py`; `app/services/lineage_service.py` | `tests/integration/test_pipeline_end_to_end.py`; `tests/unit/test_lineage_controls.py`; `tests/unit/test_trust_policy_and_lineage_guards.py` | VERIFIED | Lineage completeness guard enforces required event presence per action. |
| V2-LIN-002 | Required lineage edges (input/output refs) are emitted for raw artifact → ingest → canonical transitions. | `app/services/ingest_service.py`; `app/domain/common.py`; `app/services/lineage_service.py` | `tests/integration/test_replay_chain.py`; `tests/integration/test_pipeline_end_to_end.py` | VERIFIED | Input/output refs are serialized as lineage edges and traversable by workflow/entity queries. |
| V2-RAW-001 | Raw artifact behavior is immutable: persisted bytes are content-addressed and replay reads original payload. | `app/services/raw_store.py`; `app/services/ingest_service.py`; `app/services/replay_service.py` | `tests/architecture/test_invariants.py`; `tests/unit/test_lineage_replay.py`; `tests/integration/test_replay_chain.py` | VERIFIED | Raw storage de-duplicates by content hash and does not expose mutation APIs. |
| V2-REP-001 | Replayability metadata is recorded for canonical records (`input_artifact_hash`, transform fingerprint/version, rule execution, runtime context, replay verification hashes). | `app/services/canonicalization_service.py`; `app/services/ingest_service.py`; `app/services/replay_service.py` | `tests/unit/test_lineage_replay.py`; `tests/integration/test_replay_chain.py`; `tests/integration/test_ingest_to_canonical_flow.py` | VERIFIED | Metadata supports deterministic re-run and drift detection. |
| V2-RET-001 | Retrieval responses return envelope with `records` and `quality_event` for lookup, cohort filter, lineage traversal, and semantic search. | `app/services/retrieval_service.py` | `tests/unit/test_retrieval_service.py` | VERIFIED | `RetrievalResult` is the common envelope returned by all retrieval entry points. |
| V2-RET-002 | Retrieval record envelope contains lineage refs, policy outcomes, provenance metadata, and optional warnings for authorized and denied responses. | `app/services/retrieval_service.py`; `docs/api/retrieval.md` | `tests/unit/test_retrieval_service.py` | VERIFIED | Denied payloads are redacted while preserving traceability/provenance envelope fields. |
| V3-RAW-001 | Non-negotiable: immutable raw artifacts remain write-once/read-many and are replayed byte-identically. | `app/services/raw_store.py`; `app/services/replay_service.py` | `tests/architecture/test_invariants.py::test_raw_artifacts_are_immutable_after_persist`; `tests/integration/test_replay_chain.py` | VERIFIED | v3 reiterates v2 raw immutability as a release-blocking invariant. |
| V3-DET-001 | Non-negotiable: deterministic transforms execute before probabilistic/inferred mapping. | `app/services/semantic_resolution_service.py`; `app/services/pipeline_service.py` | `tests/architecture/test_invariants.py::test_semantic_resolution_runs_deterministic_before_probabilistic`; `tests/integration/test_pipeline_end_to_end.py` | VERIFIED | Deterministic-first execution order is asserted directly in architecture tests. |
| V3-SEM-001 | Non-negotiable: semantic state separation across asserted/canonicalized/inferred/rejected paths with explicit field ownership. | `app/domain/semantic.py`; `app/services/semantic_resolution_service.py`; `app/services/contracts.py` | `tests/architecture/test_invariants.py::test_semantic_state_separation_between_asserted_canonicalized_and_inferred`; `tests/unit/test_semantic_state_source_truth.py` | VERIFIED | Semantic contracts preserve source truth and enforce state-specific payloads. |
| V3-LIN-001 | Non-negotiable: lineage is append-only (no updates/deletes to historical events). | `app/persistence/repositories/lineage_repository.py`; `app/services/lineage_service.py` | `tests/architecture/test_invariants.py::test_lineage_is_append_only`; `tests/unit/test_lineage_controls.py` | VERIFIED | Mutation APIs explicitly raise `AppendOnlyViolationError`; append order is sequence-numbered. |
| V3-CONF-001 | Release gate must fail when any conformance row is unverified/unowned/missing decision linkage. | `scripts/check_validation_matrix.py`; `scripts/release_gate_check.py` | `tests/unit/test_validation_matrix_guard.py`; `tests/unit/test_release_gate_conformance.py` | VERIFIED | Mismatch closed by wiring matrix validation into release gate command set. |

## CI conformance guard

`python scripts/check_validation_matrix.py` validates required conformance rows and fails when:
- any required `Requirement ID` is missing,
- `Implementation owner(s)` or `Verification owner(s)` is empty/TBD,
- status is neither `VERIFIED` nor `DEVIATION_ACCEPTED`,
- `DEVIATION_ACCEPTED` rows omit a `docs/decisions/*.md` reference.

`python scripts/release_gate_check.py --version <release>` includes the validation matrix guard and fails release promotion when conformance rows are unverified/unowned.
