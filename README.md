# Biological Data OS (V1 Reference Monolith)

Biological Data OS is a FastAPI + SQLAlchemy reference implementation for deterministic-first biological data ingestion, semantic resolution, lineage-backed trust workflows, and service-level retrieval.

## Current architecture status

The repository is a **V1 monolith** with an end-to-end in-process trust-plane pipeline and database-backed persistence.

### Implemented now
- **HTTP API** route groups under `app/api/routes/`: `/health`, `/ready`, `/ingest`, `/sources`, `/canonical-records`, `/semantic-assertions`, `/semantic-artifacts`, `/review`, `/lineage`, and `/workflows`.
- **Service orchestration** in `app/services/` for ingest/canonicalization, semantic resolution, review lifecycle, lineage emission, observability, and retrieval workflows.
- **Persistence + migrations** via SQLAlchemy repositories in `app/persistence/` and Alembic revisions in `migrations/versions/`.
- **Coverage** via unit, integration, architecture, and persistence tests in `tests/`.

### Current limitations
- `GET /workflows/` currently returns an empty placeholder listing (`{"workflows": []}`), while observability and validation dashboard endpoints are implemented.
- Default runtime wiring keeps review runtime queue state in-memory (`InMemoryReviewRuntimeRepository`) unless extended by higher-level integrations.

## Repository map

- `app/api/` – FastAPI routers and route handlers.
- `app/domain/` – typed contracts and enums.
- `app/services/` – ingest/canonical/semantic/review/lineage/retrieval services.
- `app/rules/` – deterministic transformation rules and normalization.
- `app/policy/` – trust/policy evaluator primitives.
- `app/persistence/` – SQLAlchemy models and repositories.
- `migrations/` – Alembic environment and schema revisions.
- `docs/` – architecture notes, API contracts, runbooks, and release workflows.
- `tests/` – unit, integration, architecture, and persistence tests.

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

### Run API with Docker Compose (optional)

```bash
docker compose up --build api
```

Then open:
- API root: `http://127.0.0.1:8000`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

### Run test suite

```bash
pytest -q
```

## Core workflows

- Ingestion lifecycle: `docs/ingestion_lifecycle.md`
- Canonicalization pipeline: `docs/canonicalization_pipeline.md`
- Semantic resolution: `docs/semantic_resolution.md`
- Review workflow: `docs/review_workflow.md`
- Lineage querying and audit export: `docs/lineage_querying.md`

## Authoritative docs

- Architecture: `docs/architecture.md`
- API contracts: `docs/api/routes_contracts.md` and `docs/api/retrieval.md`
- Validation and conformance: `docs/validation_matrix.md`
- Current release scope/limits: `docs/current_release_scope.md`
- Documentation authority index: `docs/biological_data_os_docs_index.md`

## Operations and release docs

- Incident runbooks: `docs/runbooks/`
- Migration operations: `docs/operations/migrations.md`
- Release process + freshness gate: `docs/release_checklist.md` and `docs/doc_freshness_checklist.md`
- Archived docs and superseded notes: `docs/archive/README.md`
