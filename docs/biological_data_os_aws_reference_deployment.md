# Biological Data OS — AWS Reference Deployment

## Scope
Reference deployment profile for running API, services, persistence, and observability components on AWS while preserving current module contracts.

## Required Components
- **API compute:** ECS/Fargate service for FastAPI app (`app/main.py`, `app/api/*`).
- **Persistence:** RDS PostgreSQL for tables defined by `migrations/versions/*`.
- **Object storage:** S3 bucket for raw ingest payload snapshots and artifacts.
- **Queueing:** SQS for recompute/review async jobs aligned with `app/services/recompute_planner_service.py` and review workflows.
- **Secrets/config:** AWS Secrets Manager + SSM Parameter Store.
- **Observability:** CloudWatch metrics/logs mapped to `app/services/observability_service.py`.

## Required Runtime Configuration
- `DATABASE_URL`
- `SCHEMA_COMPATIBILITY_MODE`
- `EVENT_CATALOG_STRICT`
- `REVIEW_QUEUE_URL`
- `RAW_PAYLOAD_BUCKET`
- `TRUST_POLICY_MODE`

## Deployment Invariants
- Migration jobs must complete successfully before rolling API tasks.
- API task definition version must be traceable to git SHA and schema compatibility status.
- Trust-policy mode cannot be relaxed in production stage.
- Replay and lineage queries require read-replica consistency guarantees within documented SLO.

## Test Expectations
- Infrastructure smoke test: run health/readiness route checks after deploy (`app/api/routes/health.py`).
- Contract smoke test: run API endpoint contract suite subset.
- Data integrity smoke test: run migration + persistence checks against deployed DB clone.
- Suggested commands:
  - `pytest tests/unit/test_readiness_route.py`
  - `pytest tests/integration/test_api_endpoint_contracts.py`
  - `pytest tests/persistence/test_migrations.py`

## Module Linkage and Gaps
- **Linked modules:**
  - startup/runtime: `app/services/runtime.py`
  - db setup: `app/db.py`
  - repositories: `app/persistence/repositories/*`
- **Outstanding gaps:**
  - No committed IaC module (`terraform/` or `cdk/`) in repository yet.
  - Missing documented blue/green or canary deployment procedure.
  - No explicit runbook for cross-region failover tests.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** define a pragmatic component map without full IaC templates.
   - **Reason:** repository currently holds application + migration sources only.
2. **Deviation:** deployment validation anchored to existing pytest suites.
   - **Reason:** strongest current contract guarantees are test-native.
3. **Deviation:** keep single-database reference topology first.
   - **Reason:** lineage and replay consistency requirements are easier to verify initially.
