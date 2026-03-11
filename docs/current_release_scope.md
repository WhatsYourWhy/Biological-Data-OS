# Current release scope

## Known limitations
1. **Workflow listing endpoint is not populated yet**: `GET /workflows/` returns `{"workflows": []}` and should not be treated as a system-of-record listing API.
2. **Review runtime state is process-local by default**: runtime wiring uses `InMemoryReviewRuntimeRepository`, so queue/task state is not durable across process restarts unless extended.
3. **Raw object storage defaults to memory**: `RAW_STORE_BACKEND=memory` is the default and is non-durable; use `RAW_STORE_BACKEND=filesystem` with `RAW_STORE_PATH` for restart persistence.
4. **Container recipe gap**: `docker-compose.yml` references a Dockerfile that is not currently present in this repository.

## Runtime knobs available now
- `DATABASE_URL` for database connection configuration.
- `RAW_STORE_BACKEND` (`memory` or `filesystem`) and `RAW_STORE_PATH` for raw artifact storage behavior.
- `PolicyEvaluator.minimum_confidence` (service wiring) for confidence gating behavior.

## Out of scope for this release
- Distributed/multi-service deployment topology.
- Durable, repository-backed review queue state in default runtime wiring.
- Production vector backend wiring for semantic search (service supports optional backend injection only).
