"""add recompute queue and dependency input lineage

Revision ID: 0006_recompute_queue_and_input_lineage
Revises: 0005_validation_pipeline_outcomes
Create Date: 2026-03-04 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0006_recompute_queue_and_input_lineage"
down_revision = "0005_validation_pipeline_outcomes"
branch_labels = None
depends_on = None


def _jsonb_for_dialect() -> sa.types.TypeEngine:
    return postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def _uuid_for_dialect() -> sa.types.TypeEngine:
    return postgresql.UUID(as_uuid=True).with_variant(sa.String(36), "sqlite")


def upgrade() -> None:
    jsonb_type = _jsonb_for_dialect()
    uuid_type = _uuid_for_dialect()

    op.add_column(
        "semantic_artifact_dependencies",
        sa.Column("input_refs", jsonb_type, nullable=False, server_default=sa.text("'[]'")),
    )

    op.create_table(
        "semantic_recompute_jobs",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("object_kind", sa.String(length=64), nullable=False),
        sa.Column("object_ref", sa.String(length=255), nullable=False),
        sa.Column("object_version", sa.String(length=64), nullable=True),
        sa.Column("owner_canonical_id", sa.String(length=255), nullable=True),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("priority", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("audit_trail", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_semantic_recompute_jobs_status_priority",
        "semantic_recompute_jobs",
        ["status", "priority", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_recompute_jobs_status_priority", table_name="semantic_recompute_jobs")
    op.drop_table("semantic_recompute_jobs")
    op.drop_column("semantic_artifact_dependencies", "input_refs")
