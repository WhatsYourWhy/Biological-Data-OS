from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def _alembic_config(tmp_path: Path) -> Config:
    config = Config("alembic.ini")
    db_path = tmp_path / "migration_test.db"
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


def test_migration_upgrade_and_downgrade_are_compatible(tmp_path: Path) -> None:
    config = _alembic_config(tmp_path)

    command.upgrade(config, "head")
    engine = create_engine(config.get_main_option("sqlalchemy.url"), future=True)
    inspector = inspect(engine)

    assert "canonical_records" in inspector.get_table_names()
    assert "semantic_assertions" in inspector.get_table_names()

    semantic_columns = {column["name"] for column in inspector.get_columns("semantic_assertions")}
    assert {"assertion_id", "assertion_version", "ontology_version", "event_version"}.issubset(semantic_columns)

    canonical_columns = {column["name"] for column in inspector.get_columns("canonical_records")}
    assert {"canonical_schema_version", "resolver_version", "rule_version", "event_version"}.issubset(canonical_columns)

    command.downgrade(config, "base")
    downgraded = inspect(create_engine(config.get_main_option("sqlalchemy.url"), future=True))
    assert "canonical_records" not in downgraded.get_table_names()
