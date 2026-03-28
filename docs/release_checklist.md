# Release Checklist Template

Use this mandatory template before tagging, promoting, or announcing a release.

## Release metadata
- Release version: `vX.Y.Z`
- Release date: `YYYY-MM-DD`
- Release manager: `name`
- Evidence folder: `docs/releases/vX.Y.Z/`

## 1) Mandatory quality gates

### 1.1 Validation suite gate (must pass 100%)
- [ ] `pytest -q tests/integration tests/persistence tests/unit`
- Gate condition: **all tests pass (100%), no failures, no xfail/xpass regressions**.

### 1.2 Contract/API compatibility gate (must pass 100%)
- [ ] `pytest -q tests/unit/test_contract_schemas.py tests/integration/test_api_endpoint_contracts.py tests/unit/test_api_route_coverage.py tests/unit/test_readiness_route.py`
- Gate condition: **all contract + route coverage checks pass**.

### 1.3 Replay determinism gate (must pass 100%)
- [ ] `pytest -q tests/integration/test_replay_chain.py tests/unit/test_lineage_replay.py`
- Gate condition: **replay chain behavior is deterministic and lineage replay invariants pass**.

### 1.4 Migration verification gate (must pass 100%)
- [ ] `pytest -q tests/persistence/test_migrations.py tests/persistence/test_persistence_versioning.py`
- [ ] Verify Alembic upgrade/downgrade drill in non-prod environment.
- Gate condition: **no migration failures, no versioning regressions**.

### 1.5 Trust-plane validation gate (must pass 100%)
- [ ] `pytest -q tests/unit/test_trust_policy_and_lineage_guards.py tests/unit/test_policy_enforcement.py tests/unit/test_lineage_controls.py tests/integration/test_trust_audit_history.py`
- [ ] Confirm lineage/policy completeness policy is active.
- Gate condition: **policy checks precede transitions and required lineage artifacts are present**.

### 1.6 Stability scorecard review gate (required before release cut)
- [ ] Generate and review latest stability scorecard (`python scripts/stability_scorecard.py`).
- [ ] Confirm all scorecard indicators are green OR add approved mitigation notes in `docs/releases/vX.Y.Z/stability-scorecard-review.md`.
- Gate condition: **defect reopen rate, ingestion reliability, ambiguity rate, and policy-denial correctness reviewed before cutting release**.

### 1.7 Critical bug threshold gate (zero unresolved P0/P1 unless explicitly waived)
- [ ] Review `docs/bug_backlog.md`.
- [ ] Confirm no open P0/P1 bugs OR document explicit approved waiver in:
  - `docs/bug_backlog.md` (`Waiver` column), and
  - `docs/releases/vX.Y.Z/bug-waivers.md`.
- Gate condition: **release is blocked when any P0/P1 is open without explicit waiver**.

### 1.8 Documentation freshness gate (required)
- [ ] Complete `docs/doc_freshness_checklist.md` for this release.
- [ ] `README.md`, `docs/architecture.md`, and `docs/current_release_scope.md` reflect current routes/runtime limitations.
- [ ] `python scripts/check_agent_security_docs.py` passes (includes container setup doc validation).
- [ ] API docs (`docs/api/routes_contracts.md`, `docs/api/retrieval.md`) reflect current HTTP/service behavior.
- [ ] Runbooks/operations docs reference only active endpoints, migrations, and scripts.
- [ ] Archived docs are under `docs/archive/` and include replacement pointers.
- [ ] Release artifacts contain complete sign-off metadata (no `TBD`/`Pending` placeholders).
- Gate condition: **release-critical docs are current, non-duplicative, and traceable to code/tests**.

## 2) Release evidence archive (required)
Create and store all evidence in a versioned folder:

```text
docs/releases/vX.Y.Z/
  final-go-no-go.md
  validation-summary.md
  migration-verification.md
  trust-plane-validation.md
  bug-waivers.md
  stability-scorecard-review.md
  execution-confirmation.md
  release-evidence-checklist.md
  sign-off.md
  waivers.json
```

`release-evidence-checklist.md` must link the completed `docs/doc_freshness_checklist.md` and note the signer/date.

## 3) Sign-off (required)
Release cannot proceed without both approvals.

| Role | Owner | Decision (Approve / Block) | Date | Notes |
|---|---|---|---|---|
| Engineering | _required_ | _required_ | _required_ | |
| Platform Owner | _required_ | _required_ | _required_ | |

## 4) Final go/no-go record
- [ ] Final decision logged in `docs/releases/vX.Y.Z/sign-off.md`.
- [ ] If blocked, remediation ticket(s) linked.
- [ ] If approved, release tag + deployment record linked.


## 5) Exception waivers (strictly controlled)
Any mandatory gate exception must be explicitly approved and time-bound in `docs/releases/vX.Y.Z/waivers.json`.

Required waiver fields:
- `id`: waiver identifier
- `gate`: one of `conformance_matrix`, `contract_tests`, `replay_tests`, `migration_verification`, `policy_lineage`, `bug_threshold`
- `approver`: named approver
- `scope`: exact impacted scope (tests/services/release target)
- `expires_on`: ISO date (`YYYY-MM-DD`)
- `reason`: justification for exception

Gate condition: **waivers without explicit approver, scope, or expiry are rejected and release promotion fails**.

## 6) Post-release retrospective
- [ ] Copy and complete `docs/releases/post-release-retro-template.md` for this release.
- [ ] Link retrospective from `docs/releases/vX.Y.Z/final-go-no-go.md`.
