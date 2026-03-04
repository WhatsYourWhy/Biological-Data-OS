from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.persistence.types import GUID

JSONBType = JSONB().with_variant(JSON(), "sqlite")
UUIDType = GUID()


class SourceSystemModel(Base):
    __tablename__ = "source_systems"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    system_metadata: Mapped[dict] = mapped_column("metadata", JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    raw_artifacts: Mapped[list[RawArtifactModel]] = relationship(back_populates="source_system")


class RawArtifactModel(Base):
    __tablename__ = "raw_artifacts"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    source_system_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_systems.id"), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    artifact_uri: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    source_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    source_system: Mapped[SourceSystemModel] = relationship(back_populates="raw_artifacts")
    ingests: Mapped[list[IngestModel]] = relationship(back_populates="raw_artifact")


class IngestModel(Base):
    __tablename__ = "ingests"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    raw_artifact_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_artifacts.id"), nullable=False, index=True)
    ingestion_batch_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    schema_version: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="pass")
    validation_stages: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    normalized_payload: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    raw_artifact: Mapped[RawArtifactModel] = relationship(back_populates="ingests")
    canonical_records: Mapped[list[CanonicalRecordModel]] = relationship(back_populates="ingest")


class WorkflowRunModel(Base):
    __tablename__ = "workflow_runs"
    __table_args__ = (
        UniqueConstraint("workflow_run_id", "run_version", name="uq_workflow_runs_id_version"),
        Index("ix_workflow_runs_workflow_run_id_version", "workflow_run_id", "run_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    workflow_run_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    run_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="started", nullable=False)
    run_metadata: Mapped[dict] = mapped_column("metadata", JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    lineage_records: Mapped[list[LineageRecordModel]] = relationship(back_populates="workflow_run")


class CanonicalRecordModel(Base):
    __tablename__ = "canonical_records"
    __table_args__ = (
        UniqueConstraint("canonical_id", "record_version", name="uq_canonical_records_canonical_id_version"),
        Index("ix_canonical_records_canonical_id_version", "canonical_id", "record_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    canonical_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    record_version: Mapped[int] = mapped_column(Integer, nullable=False)
    ingest_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ingests.id"), nullable=False)
    canonical_schema_version: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="pass")
    validation_stages: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    canonical_payload: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    quality_flags: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    resolver_details: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    resolver_version: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    ingest: Mapped[IngestModel] = relationship(back_populates="canonical_records")
    semantic_assertions: Mapped[list[SemanticAssertionModel]] = relationship(back_populates="canonical_record")


class SemanticAssertionModel(Base):
    __tablename__ = "semantic_assertions"
    __table_args__ = (
        UniqueConstraint("assertion_id", "assertion_version", name="uq_semantic_assertions_assertion_id_version"),
        Index("ix_semantic_assertions_assertion_id_version", "assertion_id", "assertion_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    assertion_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    assertion_version: Mapped[int] = mapped_column(Integer, nullable=False)
    canonical_record_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("canonical_records.id"), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="pass")
    validation_stages: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    asserted_value: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    canonicalized_value: Mapped[dict | None] = mapped_column(JSONBType, nullable=True)
    inferred_value: Mapped[dict | None] = mapped_column(JSONBType, nullable=True)
    rejected_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolver_details: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    resolver_version: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    ontology_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    canonical_record: Mapped[CanonicalRecordModel] = relationship(back_populates="semantic_assertions")
    review_tasks: Mapped[list[ReviewTaskModel]] = relationship(back_populates="semantic_assertion")


class LineageRecordModel(Base):
    __tablename__ = "lineage_records"
    __table_args__ = (UniqueConstraint("workflow_run_id", "sequence_number", name="uq_lineage_workflow_sequence"),)

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workflow_runs.id"), nullable=False, index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_name: Mapped[str] = mapped_column(String(255), nullable=False)
    operation_name: Mapped[str] = mapped_column(String(255), nullable=False)
    operation_version: Mapped[str] = mapped_column(String(64), nullable=False)
    input_refs: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    output_refs: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    event_metadata: Mapped[dict] = mapped_column("metadata", JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    workflow_run: Mapped[WorkflowRunModel] = relationship(back_populates="lineage_records")


class ReviewTaskModel(Base):
    __tablename__ = "review_tasks"
    __table_args__ = (
        UniqueConstraint("task_id", "task_version", name="uq_review_tasks_task_id_version"),
        Index("ix_review_tasks_task_id_version", "task_id", "task_version"),
        Index("ix_review_tasks_status_created_at", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    task_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    task_version: Mapped[int] = mapped_column(Integer, nullable=False)
    semantic_assertion_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("semantic_assertions.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="open")
    priority: Mapped[str] = mapped_column(String(64), nullable=False, default="medium")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    validation_outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="review_required")
    validation_stages: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    assignee: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    semantic_assertion: Mapped[SemanticAssertionModel] = relationship(back_populates="review_tasks")


class SemanticArtifactVersionModel(Base):
    __tablename__ = "semantic_artifact_versions"
    __table_args__ = (
        UniqueConstraint("artifact_type", "artifact_name", "version", name="uq_semantic_artifact_versions_identity"),
        Index("ix_semantic_artifact_versions_lookup", "artifact_type", "artifact_name", "version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    activation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="inactive")
    compatibility_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    artifact_metadata: Mapped[dict] = mapped_column("metadata", JSONBType, default=dict, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class OntologySnapshotModel(Base):
    __tablename__ = "ontology_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True, index=True
    )
    term_mappings: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    deprecated_ids: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    snapshot_metadata: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AliasTableModel(Base):
    __tablename__ = "alias_tables"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True, index=True
    )
    aliases: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CrosswalkTableModel(Base):
    __tablename__ = "crosswalk_tables"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True, index=True
    )
    mappings: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ResolverVersionModel(Base):
    __tablename__ = "resolver_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True, index=True
    )
    resolver_name: Mapped[str] = mapped_column(String(255), nullable=False)
    resolver_config: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ConflictPolicyModel(Base):
    __tablename__ = "conflict_policies"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, unique=True, index=True
    )
    policy_rules: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SemanticDiffArtifactModel(Base):
    __tablename__ = "semantic_diff_artifacts"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    base_artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, index=True
    )
    target_artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False, index=True
    )
    report: Mapped[dict] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SemanticArtifactDependencyModel(Base):
    __tablename__ = "semantic_artifact_dependencies"
    __table_args__ = (
        UniqueConstraint(
            "artifact_version_id",
            "object_kind",
            "object_ref",
            "object_version",
            name="uq_semantic_artifact_dependencies_identity",
        ),
        Index("ix_semantic_artifact_dependencies_artifact_version_id", "artifact_version_id"),
        Index("ix_semantic_artifact_dependencies_owner_status", "owner_canonical_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    artifact_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semantic_artifact_versions.id"), nullable=False
    )
    object_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    object_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    object_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_canonical_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="fresh")
    stale_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_refs: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    dependency_metadata: Mapped[dict] = mapped_column("metadata", JSONBType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SemanticRecomputeJobModel(Base):
    __tablename__ = "semantic_recompute_jobs"
    __table_args__ = (
        Index("ix_semantic_recompute_jobs_status_priority", "status", "priority", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    object_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    object_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    object_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_canonical_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    audit_trail: Mapped[list] = mapped_column(JSONBType, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


@event.listens_for(LineageRecordModel, "before_update")
def _prevent_lineage_update(mapper, connection, target) -> None:  # noqa: ANN001
    raise ValueError("lineage_records_are_append_only")


@event.listens_for(LineageRecordModel, "before_delete")
def _prevent_lineage_delete(mapper, connection, target) -> None:  # noqa: ANN001
    raise ValueError("lineage_records_are_append_only")
