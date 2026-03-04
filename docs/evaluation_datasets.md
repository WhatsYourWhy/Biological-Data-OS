# Evaluation datasets: refresh and governance

This repository carries curated regression fixtures for parser/canonicalization/resolution behavior in:

- `tests/fixtures/gold/parser_semantic_lineage.json`
- `tests/fixtures/silver/parser_semantic_lineage.json`

## Dataset tiers

- **Gold**: high-confidence examples that should remain stable release-to-release.
  - Covers alias resolution (`Glu -> glucose`), unit normalization (`mg/dl`, `mg/l -> g/l`), and ambiguous semantic mapping review creation.
- **Silver**: edge-cases and operational failures that are still expected behavior.
  - Covers unresolved mappings (`blocked`) and parser failures for malformed payloads.

Each fixture case explicitly includes:

1. `expected.canonical_output`
2. `expected.semantic_state`
3. `expected.lineage_edges`

This makes fixture intent visible and reviewable in code review.

## Version-lock governance

Both datasets include a `version_lock` section for canonical and semantic rule stacks. Regression tests validate this lock in `tests/integration/test_evaluation_dataset_regressions.py`.

When any rule or resolver version changes:

1. Update rule versions in service construction (`CanonicalizationService` / `SemanticResolutionService`).
2. Regenerate or manually re-validate expected outputs from gold/silver fixtures.
3. Update each fixture's `version_lock` values.
4. Re-run regression tests.
5. Include a release note or changelog entry summarizing behavior deltas.

## Refresh cadence

Refresh datasets whenever one of the following occurs:

- rule/resolver version bump,
- ontology/term-index behavior changes,
- parser behavior changes,
- lineage event contract changes,
- incident-driven backfill (new bug class).

Recommended cadence: at least once per release candidate.

## Review and approval workflow

- **Author** prepares fixture diffs + tests.
- **Reviewer 1 (domain)** verifies canonical outputs and semantic state expectations.
- **Reviewer 2 (platform)** verifies lineage edge expectations and duplicate-detection behavior.
- **Release owner** signs off that fixture updates align with release scope.

No fixture update should merge without corresponding test updates (or explicit statement that tests are unchanged and why).
