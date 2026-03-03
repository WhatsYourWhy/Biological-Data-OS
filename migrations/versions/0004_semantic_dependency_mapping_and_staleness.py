"""add semantic artifact dependency mapping and staleness tracking

Revision ID: 0004_semantic_dependency_mapping_and_staleness
Revises: 0003_semantic_artifact_versioning_and_diff_audit
Create Date: 2026-03-03 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0004_semantic_dependency_mapping_and_staleness"
down_revision = "0003_semantic_artifact_versioning_and_diff_audit"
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
        "semantic_artifact_dependencies",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("artifact_version_id", uuid_type, sa.ForeignKey("semantic_artifact_versions.id"), nullable=False),
        sa.Column("object_kind", sa.String(length=64), nullable=False),
        sa.Column("object_ref", sa.String(length=255), nullable=False),
        sa.Column("object_version", sa.String(length=64), nullable=True),
        sa.Column("owner_canonical_id", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stale_reason", sa.Text(), nullable=True),
        sa.Column("metadata", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "artifact_version_id",
            "object_kind",
            "object_ref",
            "object_version",
            name="uq_semantic_artifact_dependencies_identity",
        ),
    )
    op.create_index(
        "ix_semantic_artifact_dependencies_artifact_version_id",
        "semantic_artifact_dependencies",
        ["artifact_version_id"],
    )
    op.create_index(
        "ix_semantic_artifact_dependencies_owner_status",
        "semantic_artifact_dependencies",
        ["owner_canonical_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_artifact_dependencies_owner_status", table_name="semantic_artifact_dependencies")
    op.drop_index("ix_semantic_artifact_dependencies_artifact_version_id", table_name="semantic_artifact_dependencies")
    op.drop_table("semantic_artifact_dependencies")
