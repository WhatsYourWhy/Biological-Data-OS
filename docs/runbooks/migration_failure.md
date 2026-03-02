# Runbook: migration failure

## Symptoms
- `alembic upgrade head` or downgrade command fails.
- App fails on startup with schema mismatch.

## Triage steps
1. Inspect current revision:
   ```bash
   alembic current
   ```
2. Inspect available history:
   ```bash
   alembic history
   ```
3. Attempt targeted upgrade/downgrade according to chain in `docs/operations/migrations.md`.
4. Run persistence checks:
   ```bash
   pytest tests/persistence/test_migrations.py tests/persistence/test_persistence_versioning.py
   ```

## Recovery
- For index-only rollback use:
  ```bash
  alembic downgrade 0001_initial_persistence_schema
  ```
- For full reset (destructive):
  ```bash
  alembic downgrade base
  alembic upgrade head
  ```
- Restore from backup if irreversible data loss risk is detected.

## Escalation
If revision graph divergence or manual DB drift is detected, freeze writes and reconcile revision state before reopening ingest workflows.
