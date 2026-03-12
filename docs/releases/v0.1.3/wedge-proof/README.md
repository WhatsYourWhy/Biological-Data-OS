# Wedge proof: PBMC ingest → canonical objects → semantic ambiguity review

## Selected wedge scenario
This release proof fixes one deterministic path end-to-end:

1. PBMC ingest payload is parsed and canonicalized.
2. Canonical sample/assay object is emitted.
3. Semantic mapping runs against a pinned ontology snapshot.
4. Ambiguous TNF mapping triggers a review task.
5. Lineage and retrieval outputs are queryable with evidence links.

Fixture source of truth: `tests/fixtures/gold/pbmc_tnf_wedge.json`.

## Pinned references
- Parser: `json-default-parser@1.0.0`
- Canonical rule set:
  - `normalize_aliases@1.0.0`
  - `normalize_units@1.0.0`
  - `apply_canonical_forms@1.0.0`
  - `apply_validations@1.0.0`
- Semantic rule set:
  - `normalize_aliases@1.0.0`
- Ontology snapshot:
  - `ontology.pbmc_cytokine.v2026-02-01`
  - ontology version `2026-02-01`
  - TNF candidate set: `LOINC:89365-1`, `SNOMEDCT:415103009`
- Workflow runtime references (wired in runtime container):
  - `InMemoryObjectStorage` (default `RAW_STORE_BACKEND=memory`)
  - `CanonicalizationService`
  - `SemanticResolutionService`
  - `InMemoryReviewRuntimeRepository`

## Deterministic replay proof
Replay the same wedge twice under pinned versions and assert stable hashes:

```bash
pytest tests/integration/test_pbmc_tnf_wedge_e2e.py
python scripts/generate_wedge_proof.py
```

Determinism evidence is stored in `replay_determinism.json`.

## Evidence artifacts
Generated artifacts for release review:

- `canonical_objects.json`
- `semantic_assertions_review_tasks.json`
- `lineage_query_output.json`
- `retrieval_response_with_evidence_links.json`
- `replay_determinism.json`

## Reproducibility steps
1. Ensure dependencies are installed (`pip install -e .[dev]`).
2. Run `python scripts/generate_wedge_proof.py`.
3. Validate deterministic replay with `pytest tests/integration/test_pbmc_tnf_wedge_e2e.py`.
4. Inspect JSON artifacts in this folder and confirm:
   - canonical payload is normalized (`analyte=tnf`),
   - semantic state is `rejected` with reason `ambiguous_mapping:tnf`,
   - review task includes `ambiguous_mapping` and `submission_impacting_workflow`,
   - lineage includes escalation/review events,
   - retrieval record contains lineage node references (`source_artifact`, `transform_run`, `workflow_run`, `ontology_version`).
