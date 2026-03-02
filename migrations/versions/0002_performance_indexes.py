"""add performance-oriented composite indexes

Revision ID: 0002_performance_indexes
Revises: 0001_initial_persistence_schema
Create Date: 2026-03-02 00:30:00
"""

from __future__ import annotations

from alembic import op

revision = "0002_performance_indexes"
down_revision = "0001_initial_persistence_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_workflow_runs_workflow_run_id_version",
        "workflow_runs",
        ["workflow_run_id", "run_version"],
    )
    op.create_index(
        "ix_canonical_records_canonical_id_version",
        "canonical_records",
        ["canonical_id", "record_version"],
    )
    op.create_index(
        "ix_semantic_assertions_assertion_id_version",
        "semantic_assertions",
        ["assertion_id", "assertion_version"],
    )
    op.create_index(
        "ix_review_tasks_task_id_version",
        "review_tasks",
        ["task_id", "task_version"],
    )
    op.create_index(
        "ix_review_tasks_status_created_at",
        "review_tasks",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_review_tasks_status_created_at", table_name="review_tasks")
    op.drop_index("ix_review_tasks_task_id_version", table_name="review_tasks")
    op.drop_index("ix_semantic_assertions_assertion_id_version", table_name="semantic_assertions")
    op.drop_index("ix_canonical_records_canonical_id_version", table_name="canonical_records")
    op.drop_index("ix_workflow_runs_workflow_run_id_version", table_name="workflow_runs")
