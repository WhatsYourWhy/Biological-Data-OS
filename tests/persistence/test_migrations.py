from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect


def _alembic_config(tmp_path: Path) -> Config:
    config = Config("alembic.ini")
    db_path = tmp_path / "migration_test.db"
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


def test_migration_chain_is_linear_and_ordered() -> None:
    config = Config("alembic.ini")
    script_dir = ScriptDirectory.from_config(config)

    revisions = list(script_dir.walk_revisions(base="base", head="heads"))
    ordered = list(reversed(revisions))
    revision_ids = [revision.revision for revision in ordered]

    assert revision_ids == [
        "0001_initial_persistence_schema",
        "0002_performance_indexes",
        "0003_semantic_artifact_versioning_and_diff_audit",
        "0004_semantic_dependency_mapping_and_staleness",
        "0005_validation_pipeline_outcomes",
        "0006_recompute_queue_and_input_lineage",
    ]
    assert ordered[0].down_revision is None
    assert ordered[1].down_revision == ordered[0].revision
    assert ordered[2].down_revision == ordered[1].revision
    assert ordered[3].down_revision == ordered[2].revision
    assert ordered[4].down_revision == ordered[3].revision
    assert ordered[5].down_revision == ordered[4].revision


def test_migration_upgrade_and_downgrade_are_compatible(tmp_path: Path) -> None:
    config = _alembic_config(tmp_path)

    command.upgrade(config, "head")
    engine = create_engine(config.get_main_option("sqlalchemy.url"), future=True)
    inspector = inspect(engine)

    assert "canonical_records" in inspector.get_table_names()
    assert "semantic_assertions" in inspector.get_table_names()

    semantic_columns = {column["name"] for column in inspector.get_columns("semantic_assertions")}
    assert {"assertion_id", "assertion_version", "ontology_version", "event_version", "validation_outcome"}.issubset(semantic_columns)

    canonical_columns = {column["name"] for column in inspector.get_columns("canonical_records")}
    assert {"canonical_schema_version", "resolver_version", "rule_version", "event_version", "validation_outcome"}.issubset(canonical_columns)

    assert "semantic_artifact_versions" in inspector.get_table_names()
    semantic_artifact_columns = {column["name"] for column in inspector.get_columns("semantic_artifact_versions")}
    assert {"artifact_type", "activation_status", "compatibility_notes"}.issubset(semantic_artifact_columns)

    assert "semantic_artifact_dependencies" in inspector.get_table_names()
    dependency_columns = {column["name"] for column in inspector.get_columns("semantic_artifact_dependencies")}
    assert {"object_kind", "object_ref", "status", "owner_canonical_id", "metadata", "input_refs"}.issubset(
        dependency_columns
    )

    assert "semantic_recompute_jobs" in inspector.get_table_names()

    command.downgrade(config, "base")
    downgraded = inspect(create_engine(config.get_main_option("sqlalchemy.url"), future=True))
    assert "canonical_records" not in downgraded.get_table_names()


def test_migrations_are_repeatable_and_support_stepwise_rollback(tmp_path: Path) -> None:
    config = _alembic_config(tmp_path)

    command.upgrade(config, "head")
    command.upgrade(config, "head")

    engine = create_engine(config.get_main_option("sqlalchemy.url"), future=True)
    inspector = inspect(engine)
    assert "ix_review_tasks_status_created_at" in {index["name"] for index in inspector.get_indexes("review_tasks")}

    command.downgrade(config, "0001_initial_persistence_schema")
    downgraded_to_v1 = inspect(create_engine(config.get_main_option("sqlalchemy.url"), future=True))
    assert "ix_review_tasks_status_created_at" not in {index["name"] for index in downgraded_to_v1.get_indexes("review_tasks")}
    assert "ix_review_tasks_task_id" in {index["name"] for index in downgraded_to_v1.get_indexes("review_tasks")}

    command.downgrade(config, "base")
    base = inspect(create_engine(config.get_main_option("sqlalchemy.url"), future=True))
    assert "review_tasks" not in base.get_table_names()
