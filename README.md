# Biological Data OS (V1 Monolith Scaffold)

Biological Data OS is a FastAPI + SQLAlchemy reference monolith for deterministic-first biological data ingestion and trustable downstream semantic resolution.

This repository now includes the V1 scaffold expected by the architecture:

- `app/` for API, domain, services, rules, adapters, and persistence abstractions.
- `migrations/` for schema versioning (Alembic).
- `tests/` for unit, integration, and persistence checks.

## Architecture Coverage (V1)

### 1) Monolith structure
Implemented in:
- API routes in `app/api/routes/`
- Domain contracts in `app/domain/`
- Services/pipeline orchestration in `app/services/`
- Repositories and persistence models in `app/persistence/`

### 2) Canonical domain contracts
Typed models are defined for core trust-plane entities, including canonical, semantic, review, ingest/source, and lineage records under `app/domain/`.

### 3) Deterministic → probabilistic flow
The core pipeline is split so that deterministic canonicalization happens before semantic resolution:
- adapters normalize source data (`app/adapters/`)
- deterministic rule engine applies transformations (`app/rules/engine.py`)
- semantic resolver emits assertions (`app/services/semantic_resolution_service.py`)

### 4) Trust-plane essentials
- Immutable raw artifact handling with content hash support (`app/services/raw_store.py`, `app/domain/ingest.py`)
- Append-only lineage recording (`app/services/lineage_service.py`)
- Review task lifecycle for ambiguity escalation (`app/services/review_service.py`, `app/domain/review.py`)

### 5) Persistence + schema versioning
- SQLAlchemy models + repositories in `app/persistence/`
- Initial migration in `migrations/versions/0001_initial_persistence_schema.py`
- Versioning and compatibility policy in `docs/persistence_versioning_policy.md`

## Replayability chain
The repository includes integration tests that exercise replayability and escalation behavior:

- raw artifact ingestion → canonical record creation
- canonical → semantic assertion generation
- ambiguity → review task creation
- lineage linking and replay checks

## Quickstart

```bash
python -m pip install -e '.[dev]'
pytest -q
uvicorn app.main:app --reload
```

## QA confidence pass commands

```bash
# full test suite
pytest -q

# targeted replayability/lineage checks
pytest -q tests/integration/test_replay_chain.py tests/unit/test_lineage_replay.py

# ambiguity escalation behavior
pytest -q tests/integration/test_ambiguity_escalation.py tests/unit/test_review_creation_on_ambiguity.py
```
