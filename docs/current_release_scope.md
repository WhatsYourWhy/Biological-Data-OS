# Current release scope

## Known limitations
1. **Workflow listing endpoint is not populated yet**: `GET /workflows/` returns `{"workflows": []}` and should not be treated as a system-of-record listing API.
2. **Review runtime defaults to in-memory mode**: `REVIEW_RUNTIME_REPOSITORY=memory` is the default and is intentionally non-durable for local dev/test speed. Any in-flight review queue state and review observability counters are reset when the API process restarts.
3. **Persistent review runtime requires explicit opt-in**: set `REVIEW_RUNTIME_REPOSITORY=persistent` to persist review tasks/decisions and workflow escalation counters in the database so they survive service restarts. This mode assumes the configured database is durable.
4. **Raw object storage defaults to memory**: `RAW_STORE_BACKEND=memory` is the default and is non-durable; use `RAW_STORE_BACKEND=filesystem` with `RAW_STORE_PATH` for restart persistence.

## Runtime knobs available now
- `DATABASE_URL` for database connection configuration.
- `REVIEW_RUNTIME_REPOSITORY` (`memory` or `persistent`) for review runtime repository durability mode.
- `RAW_STORE_BACKEND` (`memory` or `filesystem`) and `RAW_STORE_PATH` for raw artifact storage behavior.
- `PolicyEvaluator.minimum_confidence` (service wiring) for confidence gating behavior.

## Out of scope for this release
- Distributed/multi-service deployment topology.
- Durable review queue state in the default runtime wiring (`memory` remains default by design).
- Production vector backend wiring for semantic search (service supports optional backend injection only).
