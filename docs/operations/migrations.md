# Migration operations: upgrade, rollback, and compatibility checks

## Current Alembic chain

The migration graph is currently linear:

1. `0001_initial_persistence_schema`
2. `0002_performance_indexes` (depends on `0001_initial_persistence_schema`)

Operationally this means:
- Upgrades execute deterministically in revision order.
- Rollback from `head` to `0001_initial_persistence_schema` is feasible without data shape changes (index-only rollback in `0002`).
- Rollback from `0001_initial_persistence_schema` to `base` drops all persistence tables.

## Upgrade procedure

1. Validate target environment DB connectivity and backup posture.
2. Run migration to head:

   ```bash
   alembic upgrade head
   ```

3. Run persistence compatibility tests:

   ```bash
   pytest tests/persistence/test_migrations.py tests/persistence/test_persistence_versioning.py
   ```

4. Confirm application can write new records (schema/rule/resolver/ontology version fields are required).

## Rollback procedure

### Roll back one revision (safe/index-only)

Use when reverting `0002_performance_indexes`:

```bash
alembic downgrade 0001_initial_persistence_schema
```

This removes only composite performance indexes added in `0002`.

### Roll back to base (destructive)

```bash
alembic downgrade base
```

This drops persistence tables created in `0001`. Treat as destructive and restore from backup if data recovery is needed.

## Idempotence and replay/compatibility validation

Run migration checks after upgrades and before/after rollback drills:

```bash
pytest tests/persistence/test_migrations.py::test_migrations_are_repeatable_and_support_stepwise_rollback
pytest tests/persistence/test_persistence_versioning.py::test_replay_across_historical_schema_rule_resolver_versions
```

These checks validate:
- Repeatable `upgrade head` execution.
- Stepwise rollback (`head -> 0001 -> base`).
- Historical records remain readable across schema/resolver/rule/ontology version boundaries.
