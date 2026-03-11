# Doc freshness checklist (lightweight)

Use this checklist once per release before sign-off.

## Canonical docs
- [ ] `README.md` route list and runtime limitations match `app/api/router.py` and `app/services/runtime.py`.
- [ ] `docs/architecture.md` reflects actual topology (no planned/future-state language presented as implemented).
- [ ] `docs/current_release_scope.md` lists only active limitations.

## API + workflow docs
- [ ] `docs/api/routes_contracts.md` includes all mounted HTTP route groups and marks partial endpoints explicitly.
- [ ] `docs/api/retrieval.md` matches current retrieval exposure (service-level vs HTTP) and return shapes.
- [ ] Workflow docs (`ingestion_lifecycle`, `semantic_resolution`, `review_workflow`, `lineage_querying`) align with current service behavior.

## Runbooks and operations
- [ ] Runbook commands use active endpoints and script names.
- [ ] Release checklist command references match current test/script paths.
- [ ] Deprecated docs are moved under `docs/archive/` with replacement links.

## Evidence link-out
- [ ] Add the completed checklist link in `docs/releases/vX.Y.Z/release-evidence-checklist.md`.
