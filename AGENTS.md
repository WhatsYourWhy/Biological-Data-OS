# AGENTS.md

## Cursor Cloud specific instructions

### Overview

Biological Data OS is a self-contained FastAPI + SQLAlchemy monolith for biological data ingestion, semantic resolution, lineage-backed trust workflows, and retrieval. It has zero required external services and runs against SQLite by default.

### Standard local commands

- Install: `pip install -e '.[dev]'`
- Lint: `ruff check .`
- Test: `pytest -q`
- Run migrations (for dev server): `alembic upgrade head`
- Run API: `uvicorn app.main:app --reload`
- API docs: `http://127.0.0.1:8000/docs`

### Non-obvious caveats

- Add `~/.local/bin` to `PATH` (`export PATH="$HOME/.local/bin:$PATH"`) if `pytest`, `uvicorn`, `alembic`, or `ruff` are not found.
- `ruff` is configured in `pyproject.toml` but may need a separate install (`pip install ruff`) in some environments.
- `/ready` may report `raw_store` unhealthy in in-memory mode; this is expected and does not block ingestion.
- `docker-compose.yml` references a Dockerfile that is not present. Use direct local commands instead of Docker.
- Test runs use in-memory SQLite and do not require migrations; the dev server uses on-disk SQLite and does require migrations.
