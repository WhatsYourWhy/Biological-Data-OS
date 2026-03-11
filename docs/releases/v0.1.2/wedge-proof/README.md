# PBMC + TNF wedge proof runbook

## Scope
This wedge validates a single high-value workflow slice:

- PBMC assay ingest/canonicalization.
- TNF semantic resolution against a pinned ontology snapshot.
- Review escalation generation for ambiguity + submission-impacting context.
- Lineage queryability and retrieval payload output.

Fixture source of truth: `tests/fixtures/gold/pbmc_tnf_wedge.json`.

## Pinned versions and fixtures
- Parser: `json-default-parser@1.0.0`.
- Canonical rules: `normalize_aliases`, `normalize_units`, `apply_canonical_forms`, `apply_validations` at `1.0.0`.
- Semantic rules: `normalize_aliases@1.0.0`.
- Ontology snapshot: `ontology.pbmc_cytokine.v2026-02-01` with TNF candidates `LOINC:89365-1` and `SNOMEDCT:415103009`.

## Runnable E2E proof
Run the wedge E2E flow and replay determinism assertions:

```bash
pytest tests/integration/test_pbmc_tnf_wedge_e2e.py
```

## Expected artifacts from the flow
1. Canonical object with deterministic payload (`analyte=tnf`, `canonical_code=lab.tnf.pg/ml`).
2. Semantic mapping outcome `rejected` with reason `ambiguous_mapping:tnf`.
3. Review artifact with reason codes including:
   - `ambiguous_mapping`
   - `submission_impacting_workflow`
4. Lineage graph/query evidence including:
   - `semantic_assertion.created`
   - `workflow_run.agent_escalated`
   - `review_task.opened`
5. Retrieval output preserving canonical payload + semantic state + ontology version.

## Evidence bundle
See `docs/releases/v0.1.2/wedge-proof/evidence_bundle.json` for a compact expected-output snapshot used for release review.
