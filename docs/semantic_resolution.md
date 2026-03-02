# Semantic resolution

## Purpose
Map canonical analytes into semantic assertions while preserving source truth and making ambiguity explicit.

## Resolution order
1. **Deterministic candidate lookup** using `term_index`.
2. **Single deterministic match** → `CANONICALIZED` assertion with semantic code.
3. **Multiple deterministic matches** → `REJECTED` assertion + review task (`ambiguous_mapping:*`).
4. **No deterministic match** → ranked/inferred mapper fallback.
5. **No inferred candidates** → `BLOCKED` assertion (`unresolved_semantic_mapping:*`).

## Policy gate
`PolicyEvaluator.evaluate_semantic_resolution` runs before assignment and can force a `BLOCKED` semantic assertion (`policy_blocked:*`).

## Source-truth contract
`asserted_value` always preserves canonical source truth; derived mappings (`canonicalized_value`, `inferred_value`) are additive and state dependent.

## Expected lineage from pipeline orchestration
- `policy.semantic_resolution.evaluated`
- `semantic_assertion.created`
- `workflow_run.blocked` (unresolved/blocking path)
