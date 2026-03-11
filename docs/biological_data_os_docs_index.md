# Biological Data OS — Documentation Authority Index

This page defines which document is authoritative for each architecture and implementation concern.

## Authority Map

| Concern | Authoritative Document | Primary Code Modules | Notes / Gaps |
|---|---|---|---|
| API surface and endpoint contracts | `docs/biological_data_os_openapi_draft.md` | `app/api/routes/*`, `app/services/*` | OpenAPI generation automation still pending. |
| Event envelope and payload schemas | `docs/biological_data_os_event_schemas.md` | `schemas/*`, `app/services/event_catalog.py`, `app/services/schema_registry.py` | External schema registry integration not yet implemented. |
| Domain model required fields/invariants | `docs/biological_data_os_domain_models.md` | `app/domain/*`, `app/persistence/models.py` | Redaction and some enum growth plans still open. |
| Reference repository execution plan | `docs/biological_data_os_reference_repo_plan.md` | `app/*`, `tests/*`, `scripts/*` | Several CI automation gaps listed by workstream. |
| AWS reference deployment contract | `docs/biological_data_os_aws_reference_deployment.md` | `app/main.py`, `app/db.py`, `migrations/*` | IaC templates are not yet committed. |
| Validation/goldset policy | `docs/biological_data_os_validation_and_goldsets.md` | `app/rules/*`, `app/services/validation_pipeline.py`, `tests/fixtures/*` | Fixture promotion policy is pending. |
| Agent/trust policy model | `docs/biological_data_os_agent_policy_model.md` | `app/policy/*`, `app/trust_plane/*`, `app/control_plane/*` | Policy DSL/version strategy still needs formalization. |

## Additional Existing Authorities
- Route/payload cross-reference: `docs/contracts_index.md`
- Architecture constraints: `docs/architecture_invariants.md`
- Validation scenario tracking: `docs/validation_matrix.md`
- Release readiness evidence: `docs/releases/` and `docs/reports/`

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** use one explicit authority-index page rather than scattered ownership notes.
   - **Reason:** current repo has many docs and needs fast source-of-truth lookup.
2. **Deviation:** authority is tied to executable modules/tests, not just concept docs.
   - **Reason:** implementation-facing behavior is best validated through code paths.
3. **Deviation:** each authority includes active gap callouts.
   - **Reason:** this supports release planning and prevents hidden documentation debt.
