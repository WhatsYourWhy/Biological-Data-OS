# Doc freshness checklist (release gate)

Use this checklist once per release before sign-off.

## Canonical docs
- [ ] `README.md` route list and runtime limitations match `app/api/router.py` and `app/services/runtime.py`.
- [ ] Setup instructions stay runnable: Docker assets and docs are aligned (`docker-compose.yml`, `Dockerfile`, `README.md`, `AGENTS.md`).
- [ ] `docs/architecture.md` reflects actual topology (no planned/future-state language presented as implemented).
- [ ] `docs/current_release_scope.md` lists only active limitations.
- [ ] `docs/biological_data_os_docs_index.md` points to current authorities and not archived docs.

## API + workflow docs
- [ ] `docs/api/routes_contracts.md` includes all mounted HTTP route groups and marks partial endpoints explicitly.
- [ ] `docs/api/retrieval.md` matches current retrieval exposure (service-level vs HTTP) and return shapes.
- [ ] Workflow docs (`ingestion_lifecycle`, `semantic_resolution`, `review_workflow`, `lineage_querying`) align with current service behavior.

## Runbooks and operations
- [ ] Runbook commands use active endpoints and script names.
- [ ] `docs/operations/migrations.md` matches current Alembic revision chain and migration validation commands.
- [ ] Release checklist command references match current test/script paths.
- [ ] Deprecated docs are moved under `docs/archive/` with replacement links.

## Release evidence completeness
- [ ] Release artifact sign-off metadata is complete (no `TBD`/`Pending` placeholders in `docs/releases/<version>/*`).
- [ ] `python scripts/check_agent_security_docs.py` output is captured or linked in release evidence.
- [ ] Completed checklist is linked from release evidence (for example `docs/releases/<version>/release-evidence-checklist.md` or equivalent go/no-go file).
