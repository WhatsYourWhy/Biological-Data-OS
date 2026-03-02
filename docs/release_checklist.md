# Release validation checklist

Use this checklist before tagging or promoting the current release.

## 1) Environment + dependency sanity
- [ ] `python -m pip install -e '.[dev]'`
- [ ] `alembic upgrade head`
- [ ] API starts locally (`uvicorn app.main:app --reload`)

## 2) Automated test validation
- [ ] `pytest -q`
- [ ] `pytest -q tests/integration/test_pipeline_end_to_end.py tests/integration/test_replay_chain.py`
- [ ] `pytest -q tests/unit/test_policy_enforcement.py tests/unit/test_lineage_controls.py`
- [ ] `pytest -q tests/persistence/test_migrations.py tests/persistence/test_persistence_versioning.py`

## 3) Workflow smoke validation
- [ ] Execute one deterministic happy-path pipeline run and verify canonical + semantic outputs.
- [ ] Execute one ambiguity sample and confirm review task creation.
- [ ] Execute one unresolved semantic sample and confirm blocked workflow behavior.

## 4) Lineage completeness validation
- [ ] Verify workflow emits critical events (start, ingest, canonical, semantic, terminal).
- [ ] Validate `event_prefix`, `workflow_run_id`, and entity (`record_type` + `record_id`) lineage queries.
- [ ] Export at least one workflow audit bundle and review completeness.

## 5) Operational readiness
- [ ] Review known limitations/non-goals in `docs/current_release_scope.md`.
- [ ] Confirm migration rollback drill (`head -> 0001 -> base`) in non-prod environment.
- [ ] Confirm incident runbooks under `docs/runbooks/` are current.

## 6) Sign-off
- [ ] Architecture docs updated for shipped behavior.
- [ ] Release notes include behavior changes and known gaps.
- [ ] Final go/no-go approval recorded.
