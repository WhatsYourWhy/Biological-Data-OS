# Trust Plane Validation Report

## Scope
Validation was executed for five trust-plane guarantees:

1. Policy checks execute before state transitions in canonicalization, semantic resolution, and review resolution paths.
2. Lineage records are append-only and emitted for every state-changing action.
3. Audit trails can reconstruct an entity history from raw artifact through canonical/review current state.
4. CI fails when required lineage artifacts are missing.
5. CI fails when required policy artifacts are missing.

## Implementation Updates

- Added lineage policy requirements so semantic resolution and review resolution actions now require policy-evaluation artifacts in addition to state-transition lineage events.
- Updated review resolution flow so policy evaluation and policy lineage emission occur inside the completeness guard before any task state update.
- Updated pipeline semantic resolution flow to emit `policy.semantic_resolution.evaluated` before `semantic_assertion.created`.
- Added an ingest guard that fails processing if canonicalization policy artifacts (`policy_decisions`) are absent from canonical metadata.

## Automated Validation Coverage

### 1) Policy checks before state transitions

- `test_canonicalization_policy_gate_blocks_state_transition` verifies canonical promotion is blocked with `CanonicalPromotionBlockedError` when policy denies promotion.
- `test_semantic_resolution_policy_gate_blocks_state_transition` verifies semantic policy denial produces `SemanticState.BLOCKED` and no review task.
- `test_pipeline_semantic_policy_event_precedes_state_transition` verifies `policy.semantic_resolution.evaluated` occurs before `semantic_assertion.created`.
- `test_review_resolution_policy_event_precedes_state_transition` verifies policy evaluation is emitted and resolution state transitions do not occur when policy denies review resolution.

### 2) Append-only lineage + state-changing lineage emission

- `test_lineage_is_append_only_and_reconstructs_full_entity_history` verifies event IDs are strictly append-only after review resolution.
- The same test verifies emission and linkage across `raw_artifact.stored -> ingest.received -> canonical_record.created -> semantic_assertion.created -> review_task.opened -> review_task.resolved -> semantic_assertion.rejected`.

### 3) Full audit reconstruction

- `test_lineage_is_append_only_and_reconstructs_full_entity_history` reconstructs references from raw artifact to ingest and canonical record, then validates semantic/review terminal state.
- Hash-chained audit export is validated by checking event count and non-genesis final hash.

### 4) CI failure when artifacts are missing

- `test_ingest_emits_required_policy_and_lineage_artifacts` enforces presence of ingest policy and canonical lineage artifacts.
- `test_ingest_fails_when_canonical_policy_artifact_is_missing` enforces runtime failure when canonical policy artifacts are missing.
- `LineageService.enforce_completeness` now enforces policy events for semantic and review resolution actions through `REQUIRED_EVENTS_BY_ACTION`.

## Executed Commands

```bash
pytest -q tests/unit/test_trust_policy_and_lineage_guards.py tests/integration/test_trust_audit_history.py tests/unit/test_lineage_controls.py
pytest -q tests/unit/test_policy_enforcement.py tests/integration/test_ingest_to_canonical_flow.py
```

All listed commands passed in this environment.
