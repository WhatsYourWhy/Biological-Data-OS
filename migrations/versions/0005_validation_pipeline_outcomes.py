"""add validation outcome persistence and indexes

Revision ID: 0005_validation_pipeline_outcomes
Revises: 0004_semantic_dependency_mapping_and_staleness
Create Date: 2026-03-04 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_validation_pipeline_outcomes"
down_revision = "0004_semantic_dependency_mapping_and_staleness"
branch_labels = None
depends_on = None


def _jsonb_for_dialect() -> sa.types.TypeEngine:
    return postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    jsonb_type = _jsonb_for_dialect()

    op.add_column("ingests", sa.Column("validation_outcome", sa.String(length=32), server_default="pass", nullable=False))
    op.add_column("ingests", sa.Column("validation_stages", jsonb_type, server_default="[]", nullable=False))

    op.add_column(
        "canonical_records",
        sa.Column("validation_outcome", sa.String(length=32), server_default="pass", nullable=False),
    )
    op.add_column("canonical_records", sa.Column("validation_stages", jsonb_type, server_default="[]", nullable=False))

    op.add_column(
        "semantic_assertions",
        sa.Column("validation_outcome", sa.String(length=32), server_default="pass", nullable=False),
    )
    op.add_column("semantic_assertions", sa.Column("validation_stages", jsonb_type, server_default="[]", nullable=False))

    op.add_column(
        "review_tasks",
        sa.Column("validation_outcome", sa.String(length=32), server_default="review_required", nullable=False),
    )
    op.add_column("review_tasks", sa.Column("validation_stages", jsonb_type, server_default="[]", nullable=False))

    op.create_index("ix_ingests_validation_outcome", "ingests", ["validation_outcome"])
    op.create_index("ix_canonical_records_validation_outcome", "canonical_records", ["validation_outcome"])
    op.create_index("ix_semantic_assertions_validation_outcome", "semantic_assertions", ["validation_outcome"])
    op.create_index("ix_review_tasks_validation_outcome", "review_tasks", ["validation_outcome"])


def downgrade() -> None:
    op.drop_index("ix_review_tasks_validation_outcome", table_name="review_tasks")
    op.drop_index("ix_semantic_assertions_validation_outcome", table_name="semantic_assertions")
    op.drop_index("ix_canonical_records_validation_outcome", table_name="canonical_records")
    op.drop_index("ix_ingests_validation_outcome", table_name="ingests")

    op.drop_column("review_tasks", "validation_stages")
    op.drop_column("review_tasks", "validation_outcome")
    op.drop_column("semantic_assertions", "validation_stages")
    op.drop_column("semantic_assertions", "validation_outcome")
    op.drop_column("canonical_records", "validation_stages")
    op.drop_column("canonical_records", "validation_outcome")
    op.drop_column("ingests", "validation_stages")
    op.drop_column("ingests", "validation_outcome")
