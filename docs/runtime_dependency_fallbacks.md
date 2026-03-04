# Runtime dependency and storage fallback behavior

The FastAPI runtime now builds service instances via dependency providers rather than module-level singletons.

## Storage backend selection

`RawStoreService` uses `RAW_STORE_BACKEND` at startup:

- `filesystem`: stores raw payload bytes under `RAW_STORE_PATH` (default: `.runtime/raw_store`).
- `memory` (default): uses in-process `InMemoryObjectStorage`.

## Local/dev fallback mode

In-memory mode is intentionally retained for tests and local development:

- It avoids filesystem setup for unit tests.
- It resets object data on process restart.
- Runtime review state is repository-backed but still in-memory by default unless a persistent backend is wired.

For persistent local behavior, set:

```bash
export RAW_STORE_BACKEND=filesystem
export RAW_STORE_PATH=.runtime/raw_store
```
