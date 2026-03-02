# Biological Data OS (V1 Reference Monolith)

Biological Data OS is a FastAPI + SQLAlchemy reference implementation for deterministic-first biological data ingestion, semantic resolution, and lineage-backed trust workflows.

## Current architecture status

The repository is currently in a **V1 monolith scaffold** state with the core trust-plane pipeline implemented end-to-end in-process.

### Implemented now
- **API layer** with domain route groups under `app/api/routes/` (`/ingest`, `/canonical-records`, `/semantic-assertions`, `/review`, `/lineage`, `/workflows`, `/sources`).
- **Domain contracts** in `app/domain/` for ingest, canonical, semantic, review, and lineage entities.
- **Service orchestration** in `app/services/` with deterministic ingest/canonicalization, semantic resolution, review task lifecycle, replay verification, and lineage emission.
- **Persistence + migrations** via SQLAlchemy repositories in `app/persistence/` and Alembic revisions under `migrations/versions/`.
- **Coverage** via unit/integration/persistence tests in `tests/`.

### In progress / partial
- Some HTTP route handlers are intentionally lightweight placeholders (for example ingest/workflow listing routes), while the primary business workflow is exercised through service-layer orchestration and tests.

## Repository map

- `app/api/` – FastAPI routers and route handlers.
- `app/domain/` – typed contracts and enums.
- `app/services/` – ingest/canonical/semantic/review/lineage/replay services.
- `app/rules/` – deterministic transformation rules and normalization.
- `app/policy/` – trust/policy evaluator primitives.
- `app/persistence/` – SQLAlchemy models and repositories.
- `migrations/` – Alembic environment and schema revisions.
- `docs/` – architecture notes, lifecycle docs, runbooks, and release checklist.
- `tests/` – unit, integration, and persistence tests.

## Setup

### Prerequisites
- Python 3.11+
- `pip`

### Install

```bash
python -m pip install -e '.[dev]'
```

### Optional database configuration
By default, the app uses:

```text
sqlite:///./bio_data_os.db
```

You can override it with:

```bash
export DATABASE_URL='sqlite:///./bio_data_os.db'
```

### Apply migrations

```bash
alembic upgrade head
```

## Run instructions

### Run API locally

```bash
uvicorn app.main:app --reload
```

Then open:
- API root: `http://127.0.0.1:8000`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

### Run test suite

```bash
pytest -q
```

## Core workflows

### 1) Ingestion lifecycle
`PipelineService.run` calls `IngestService.ingest`, which:
1. emits `workflow_run.started`
2. evaluates ingest access policy
3. stores immutable raw artifact
4. validates parser + schema envelope
5. creates ingest record
6. canonicalizes into canonical record
7. verifies replay hash stability
8. emits completion lineage events

Reference: `docs/ingestion_lifecycle.md`.

### 2) Canonicalization pipeline
Canonicalization is deterministic-first and rule-driven:
- structured ingest payload enters `CanonicalizationService`
- rules normalize aliases/units and enforce contract shape
- promotion policy checks gate canonical record creation

Reference: `docs/canonicalization_pipeline.md`.

### 3) Semantic resolution
Semantic resolution executes in priority order:
1. deterministic dictionary match
2. ambiguity escalation (`REJECTED` + review task)
3. ranked/inferred fallback
4. unresolved mapping hard block (`BLOCKED`)

Reference: `docs/semantic_resolution.md`.

### 4) Review workflow
Review tasks open for ambiguous semantic assertions and can be resolved by authorized actors. Resolution emits policy and lineage events.

Reference: `docs/review_workflow.md`.

### 5) Lineage querying and audit export
Lineage APIs support:
- event prefix filtering
- workflow-scoped timelines
- entity-scoped timelines (`record_type` + `record_id`)
- workflow audit bundle export

Reference: `docs/lineage_querying.md`.

## Runbooks and release operations

- Incident runbooks: `docs/runbooks/`
- Migration operations: `docs/operations/migrations.md`
- Release validation checklist: `docs/release_checklist.md`
- Current release scope/limits: `docs/current_release_scope.md`
