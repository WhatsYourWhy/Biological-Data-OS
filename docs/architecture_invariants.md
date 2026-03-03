# Architecture invariants

These invariants are non-negotiable trust-plane guardrails. Any regression should fail in CI.

## Invariants and executable checks

1. **Raw artifacts are immutable after ingest persistence.**
   - Test: `test_raw_artifacts_are_immutable_after_persist`.
2. **Deterministic transforms execute before probabilistic/inferred mapping.**
   - Test: `test_semantic_resolution_runs_deterministic_before_probabilistic`.
3. **Semantic state separation is enforced across asserted/canonicalized/inferred payloads.**
   - Test: `test_semantic_state_separation_between_asserted_canonicalized_and_inferred`.
4. **Lineage is append-only.**
   - Test: `test_lineage_is_append_only`.

Primary test module: `tests/architecture/test_invariants.py`. Reusable assertion helpers: `tests/helpers/invariants.py`.
