"""initial persistence schema

Revision ID: 0001_initial_persistence_schema
Revises: None
Create Date: 2026-03-02 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial_persistence_schema"
down_revision = None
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
        "source_systems",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("metadata", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "workflow_runs",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("workflow_run_id", sa.String(length=255), nullable=False),
        sa.Column("run_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("metadata", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workflow_run_id", "run_version", name="uq_workflow_runs_id_version"),
    )
    op.create_index("ix_workflow_runs_workflow_run_id", "workflow_runs", ["workflow_run_id"])

    op.create_table(
        "raw_artifacts",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("source_system_id", uuid_type, sa.ForeignKey("source_systems.id"), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column("media_type", sa.String(length=128), nullable=False),
        sa.Column("artifact_uri", sa.String(length=1024), nullable=True),
        sa.Column("source_metadata", jsonb_type, nullable=False),
        sa.Column("evidence", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_raw_artifacts_content_hash", "raw_artifacts", ["content_hash"])

    op.create_table(
        "ingests",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("raw_artifact_id", uuid_type, sa.ForeignKey("raw_artifacts.id"), nullable=False),
        sa.Column("ingestion_batch_id", sa.String(length=255), nullable=False),
        sa.Column("schema_version", sa.String(length=64), nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("normalized_payload", jsonb_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ingests_raw_artifact_id", "ingests", ["raw_artifact_id"])
    op.create_index("ix_ingests_ingestion_batch_id", "ingests", ["ingestion_batch_id"])

    op.create_table(
        "canonical_records",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("canonical_id", sa.String(length=255), nullable=False),
        sa.Column("record_version", sa.Integer(), nullable=False),
        sa.Column("ingest_id", uuid_type, sa.ForeignKey("ingests.id"), nullable=False),
        sa.Column("canonical_schema_version", sa.String(length=64), nullable=False),
        sa.Column("canonical_payload", jsonb_type, nullable=False),
        sa.Column("quality_flags", jsonb_type, nullable=False),
        sa.Column("resolver_details", jsonb_type, nullable=False),
        sa.Column("resolver_version", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=64), nullable=False),
        sa.Column("evidence", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("canonical_id", "record_version", name="uq_canonical_records_canonical_id_version"),
    )
    op.create_index("ix_canonical_records_canonical_id", "canonical_records", ["canonical_id"])
    op.create_table(
        "semantic_assertions",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("assertion_id", sa.String(length=255), nullable=False),
        sa.Column("assertion_version", sa.Integer(), nullable=False),
        sa.Column("canonical_record_id", uuid_type, sa.ForeignKey("canonical_records.id"), nullable=False),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("asserted_value", jsonb_type, nullable=False),
        sa.Column("canonicalized_value", jsonb_type, nullable=True),
        sa.Column("inferred_value", jsonb_type, nullable=True),
        sa.Column("rejected_reason", sa.Text(), nullable=True),
        sa.Column("resolver_details", jsonb_type, nullable=False),
        sa.Column("resolver_version", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=64), nullable=False),
        sa.Column("ontology_version", sa.String(length=64), nullable=False),
        sa.Column("evidence", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("assertion_id", "assertion_version", name="uq_semantic_assertions_assertion_id_version"),
    )
    op.create_index("ix_semantic_assertions_assertion_id", "semantic_assertions", ["assertion_id"])
    op.create_index("ix_semantic_assertions_canonical_record_id", "semantic_assertions", ["canonical_record_id"])

    op.create_table(
        "lineage_records",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("workflow_run_id", uuid_type, sa.ForeignKey("workflow_runs.id"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("event_name", sa.String(length=255), nullable=False),
        sa.Column("operation_name", sa.String(length=255), nullable=False),
        sa.Column("operation_version", sa.String(length=64), nullable=False),
        sa.Column("input_refs", jsonb_type, nullable=False),
        sa.Column("output_refs", jsonb_type, nullable=False),
        sa.Column("metadata", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workflow_run_id", "sequence_number", name="uq_lineage_workflow_sequence"),
    )
    op.create_index("ix_lineage_records_workflow_run_id", "lineage_records", ["workflow_run_id"])

    op.create_table(
        "review_tasks",
        sa.Column("id", uuid_type, primary_key=True, nullable=False),
        sa.Column("task_id", sa.String(length=255), nullable=False),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("semantic_assertion_id", uuid_type, sa.ForeignKey("semantic_assertions.id"), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("priority", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("assignee", sa.String(length=255), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("evidence", jsonb_type, nullable=False),
        sa.Column("event_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("task_id", "task_version", name="uq_review_tasks_task_id_version"),
    )
    op.create_index("ix_review_tasks_task_id", "review_tasks", ["task_id"])
    op.create_index("ix_review_tasks_semantic_assertion_id", "review_tasks", ["semantic_assertion_id"])


def downgrade() -> None:
    op.drop_index("ix_review_tasks_semantic_assertion_id", table_name="review_tasks")
    op.drop_index("ix_review_tasks_task_id", table_name="review_tasks")
    op.drop_table("review_tasks")

    op.drop_index("ix_lineage_records_workflow_run_id", table_name="lineage_records")
    op.drop_table("lineage_records")

    op.drop_index("ix_semantic_assertions_canonical_record_id", table_name="semantic_assertions")
    op.drop_index("ix_semantic_assertions_assertion_id", table_name="semantic_assertions")
    op.drop_table("semantic_assertions")

    op.drop_index("ix_canonical_records_canonical_id", table_name="canonical_records")
    op.drop_table("canonical_records")

    op.drop_index("ix_ingests_ingestion_batch_id", table_name="ingests")
    op.drop_index("ix_ingests_raw_artifact_id", table_name="ingests")
    op.drop_table("ingests")

    op.drop_index("ix_raw_artifacts_content_hash", table_name="raw_artifacts")
    op.drop_table("raw_artifacts")

    op.drop_index("ix_workflow_runs_workflow_run_id", table_name="workflow_runs")
    op.drop_table("workflow_runs")
    op.drop_table("source_systems")
