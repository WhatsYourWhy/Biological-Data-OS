# Biological Data OS

Biological Data OS is a single-service API for ingesting biological data, normalizing it into a canonical shape, attaching semantic interpretations, and recording lineage events for auditability.

It is implemented as a FastAPI + SQLAlchemy monolith and runs locally with SQLite by default.

## What this project does (today)

At a high level, the service processes incoming records through a deterministic pipeline:

1. Accepts an ingest request (`POST /ingest/`).
2. Stores raw payload bytes as an artifact.
3. Creates normalized (canonical) records.
4. Produces semantic assertions/artifacts from canonical data.
5. Applies policy and validation checks.
6. Emits lineage events so processing decisions can be traced.
7. Exposes query/listing endpoints for records, assertions, workflows, review state, and lineage.

This repository includes API routes, service-layer orchestration, persistence models/repositories, migrations, and tests in one codebase.

## Who this is for

- **Researchers / domain experts**: inspect how biological payloads become canonical records and semantic assertions.
- **Platform/data engineers**: run and extend a deterministic-first ingest + lineage pipeline.
- **Review/compliance stakeholders**: inspect workflow status, validation outcomes, and lineage/audit exports.
- **Developers new to the stack**: run everything locally without external infrastructure.

## Architecture at a glance

- **API layer**: FastAPI routers under `app/api/routes/`.
- **Service layer**: orchestration under `app/services/`.
- **Domain contracts/types**: `app/domain/` and `app/services/contracts.py`.
- **Policy/rules**: deterministic transforms and trust/policy logic in `app/rules/`, `app/policy/`, and `app/trust_plane/`.
- **Persistence**: SQLAlchemy models and repositories under `app/persistence/`.
- **Migrations**: Alembic scripts in `migrations/`.

## HTTP API surface

Mounted route groups:

- `GET /health`
- `GET /ready`
- `POST /ingest/`
- `GET|POST|PATCH|DELETE /sources...`
- `GET /canonical-records/`
- `GET /semantic-assertions/`
- `POST /semantic-artifacts/...`
- `GET /review/`
- `GET /review/observability`
- `GET /lineage/`
- `GET /lineage/audit-export/{workflow_run_id}`
- `GET /workflows/`
- `GET /workflows/observability`
- `GET /workflows/validation/outcomes/by-source-family`
- `GET /workflows/validation/outcomes/by-connector-version`
- `GET /workflows/semantic/staleness/by-object-kind`

Interactive docs are available at `/docs` when the server is running.

## Runtime behavior and defaults

### Database

- Default DB URL: `sqlite:///./bio_data_os.db`
- Override with `DATABASE_URL`.

### Review runtime repository

- `REVIEW_RUNTIME_REPOSITORY=memory` (default): in-memory review runtime state (non-durable across process restarts).
- `REVIEW_RUNTIME_REPOSITORY=persistent`: persist review runtime data in the configured database.

### Raw artifact storage

- `RAW_STORE_BACKEND=memory` (default): in-memory raw payload store (non-durable across process restarts).
- `RAW_STORE_BACKEND=filesystem`: file-backed raw store.
- `RAW_STORE_PATH`: directory used when filesystem backend is selected.

## Quickstart (local)

### 1) Install

```bash
python -m pip install -e '.[dev]'
```

If tools like `pytest`, `uvicorn`, `alembic`, or `ruff` are not found, add:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### 2) Apply migrations

```bash
alembic upgrade head
```

### 3) Run API

```bash
uvicorn app.main:app --reload
```

Then open:

- `http://127.0.0.1:8000`
- `http://127.0.0.1:8000/docs`

### 4) Run tests

```bash
pytest -q
```

### 5) Lint

```bash
ruff check .
```

## Docker (optional)

```bash
docker compose up --build api
```

## Repository map

- `app/api/` – FastAPI routing layer.
- `app/services/` – ingest/canonical/semantic/review/lineage/workflow orchestration.
- `app/domain/` – enums and domain contracts.
- `app/rules/` – deterministic canonicalization and normalization rules.
- `app/policy/` – policy/trust evaluators.
- `app/persistence/` – SQLAlchemy models/repositories.
- `migrations/` – Alembic migration config and revisions.
- `docs/` – architecture, API contracts, workflows, runbooks, and operations.
- `tests/` – unit/integration/architecture/persistence coverage.

## Scope notes

This is currently a **monolith reference implementation** intended for local/dev and iterative extension. It is designed to be self-contained, with minimal required infrastructure.

For deeper implementation detail, start with:

- `docs/architecture.md`
- `docs/api/routes_contracts.md`
- `docs/review_workflow.md`
- `docs/lineage_querying.md`
- `docs/operations/migrations.md`
