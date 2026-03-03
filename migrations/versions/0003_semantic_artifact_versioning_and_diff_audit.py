"""add semantic artifact versioning and diff audit tables

Revision ID: 0003_semantic_artifact_versioning_and_diff_audit
Revises: 0002_performance_indexes
Create Date: 2026-03-03 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0003_semantic_artifact_versioning_and_diff_audit"
down_revision = "0002_performance_indexes"
branch_labels = None
depends_on = None


def _jsonb_for_dialect() -> sa.types.TypeEngine:
    return postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def _uuid_for_dialect() -> sa.types.TypeEngine:
    return postgresql.UUID(as_uuid=True).with_variant(sa.String(36), "sqlite")


def upgrade() -> None:
    uuid_type = _uuid_for_dialect()
    jsonb_type = _jsonb_for_dialect()

    op.create_table(
        "semantic_artifact_versions",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_type", sa.String(length=64), nullable=False),
        sa.Column("artifact_name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("activation_status", sa.String(length=32), nullable=False),
        sa.Column("compatibility_notes", sa.Text(), nullable=True),
        sa.Column("metadata", jsonb_type, nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("artifact_type", "artifact_name", "version", name="uq_semantic_artifact_versions_identity"),
    )
    op.create_index(
        "ix_semantic_artifact_versions_lookup",
        "semantic_artifact_versions",
        ["artifact_type", "artifact_name", "version"],
    )

    op.create_table(
        "ontology_snapshots",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True),
        sa.Column("term_mappings", jsonb_type, nullable=False),
        sa.Column("deprecated_ids", jsonb_type, nullable=False),
        sa.Column("snapshot_metadata", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ontology_snapshots_artifact_version_id", "ontology_snapshots", ["artifact_version_id"])

    op.create_table(
        "alias_tables",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True),
        sa.Column("aliases", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_alias_tables_artifact_version_id", "alias_tables", ["artifact_version_id"])

    op.create_table(
        "crosswalk_tables",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True),
        sa.Column("mappings", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_crosswalk_tables_artifact_version_id", "crosswalk_tables", ["artifact_version_id"])

    op.create_table(
        "resolver_versions",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True),
        sa.Column("resolver_name", sa.String(length=255), nullable=False),
        sa.Column("resolver_config", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_resolver_versions_artifact_version_id", "resolver_versions", ["artifact_version_id"])

    op.create_table(
        "conflict_policies",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True),
        sa.Column("policy_rules", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_conflict_policies_artifact_version_id", "conflict_policies", ["artifact_version_id"])

    op.create_table(
        "semantic_diff_artifacts",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("base_artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False),
        sa.Column("target_artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False),
        sa.Column("report", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_semantic_diff_artifacts_base_artifact_version_id",
        "semantic_diff_artifacts",
        ["base_artifact_version_id"],
    )
    op.create_index(
        "ix_semantic_diff_artifacts_target_artifact_version_id",
        "semantic_diff_artifacts",
        ["target_artifact_version_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_diff_artifacts_target_artifact_version_id", table_name="semantic_diff_artifacts")
    op.drop_index("ix_semantic_diff_artifacts_base_artifact_version_id", table_name="semantic_diff_artifacts")
    op.drop_table("semantic_diff_artifacts")

    op.drop_index("ix_conflict_policies_artifact_version_id", table_name="conflict_policies")
    op.drop_table("conflict_policies")

    op.drop_index("ix_resolver_versions_artifact_version_id", table_name="resolver_versions")
    op.drop_table("resolver_versions")

    op.drop_index("ix_crosswalk_tables_artifact_version_id", table_name="crosswalk_tables")
    op.drop_table("crosswalk_tables")

    op.drop_index("ix_alias_tables_artifact_version_id", table_name="alias_tables")
    op.drop_table("alias_tables")

    op.drop_index("ix_ontology_snapshots_artifact_version_id", table_name="ontology_snapshots")
    op.drop_table("ontology_snapshots")

    op.drop_index("ix_semantic_artifact_versions_lookup", table_name="semantic_artifact_versions")
    op.drop_table("semantic_artifact_versions")

