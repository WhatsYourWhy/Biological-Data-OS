# Bug Backlog

| Bug ID | Severity | Owner | Status | Summary | Reproducibility steps | Impacted module path |
|---|---|---|---|---|---|---|
| BUG-001 | P1 | Data Platform / Retrieval | Closed (fixed) | Semantic search returned stale canonical versions instead of latest only. | 1) Create canonical record `canonical-r1` version 1. 2) Create version 2 for same canonical ID. 3) Run `RetrievalService.semantic_search` with vector hit `canonical-r1`. 4) Observe duplicate stale rows. | `app/services/retrieval_service.py`, `app/persistence/repositories/canonical_repository.py` |
| BUG-002 | P2 | Data Quality / Rules | Closed (fixed) | Validation rule accepted boolean values as numeric measurements because `bool` subclasses `int`. | 1) Call `apply_validations({'analyte': 'crp', 'value': True, 'unit': 'mg/L'})`. 2) Observe no numeric validation error. | `app/rules/validations.py` |
| BUG-003 | P2 | Platform API | Closed (fixed) | `GET /lineage` ignored `event_prefix` when `workflow_run_id` or entity filters were provided. | 1) Emit workflow lineage events with different prefixes. 2) Query with `event_prefix` + workflow/entity filter. 3) Observe unfiltered records. | `app/api/lineage.py` |
| BUG-004 | P1 | Workflow Governance / Review | Closed (fixed) | Review reject lifecycle stored rejected decisions as `RESOLVED` and allowed duplicate terminal resolutions. | 1) Open review task. 2) Resolve with `decision='rejected'`; status persists as `resolved` instead of `rejected`. 3) Resolve same task again; second terminal transition is accepted. | `app/services/review_service.py` |
| BUG-005 | P1 | Trust Plane / Lineage | Closed (fixed) | Audit export emitted signed bundles for incomplete workflow lineage, enabling promotion with lineage gaps. | 1) Append only `workflow_run.started` for a workflow. 2) Call `LineageService.export_audit_bundle`. 3) Observe bundle returned without terminal workflow event. | `app/services/lineage_service.py` |

## Focused defect sweep coverage
- Ingest + canonicalization flow: targeted path validation and policy/lineage checks run (`tests/integration/test_ingest_to_canonical_flow.py`, `tests/unit/test_trust_policy_and_lineage_guards.py`).
- Semantic resolution ambiguity/escalation paths: ambiguous mapping and escalation checks run (`tests/integration/test_ambiguity_escalation.py`, `tests/unit/test_escalation_triggers.py`).
- Review open/resolve/reject lifecycle: added and executed dedicated lifecycle regressions (`tests/unit/test_review_lifecycle.py`).
- Lineage completeness enforcement and audit export: added and executed audit export completeness regression (`tests/unit/test_lineage_controls.py::test_audit_export_rejects_incomplete_workflow_lineage`).
