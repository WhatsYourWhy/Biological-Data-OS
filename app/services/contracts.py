from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import ReviewPriority, SemanticState


class IngestEnvelopeContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_type: str
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    schema_version: str
    payload: dict[str, Any]

    @model_validator(mode="after")
    def validate_schema_and_payload(self) -> "IngestEnvelopeContract":
        if self.schema_version != "v1":
            raise ValueError(f"unsupported_schema:{self.schema_version}")
        if not self.payload:
            raise ValueError("payload must not be empty")
        return self


class CanonicalRecordContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_id: str
    ingest_record_ref: UUID
    canonical_payload: dict[str, Any]

    @model_validator(mode="after")
    def validate_shape(self) -> "CanonicalRecordContract":
        required = {"sample_id", "analyte", "value", "unit"}
        missing = sorted(required.difference(self.canonical_payload.keys()))
        if missing:
            raise ValueError(f"missing_canonical_fields:{','.join(missing)}")
        return self


class SemanticAssertionContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_record_ref: UUID
    state: SemanticState
    asserted_value: dict[str, Any]
    canonicalized_value: dict[str, Any] | None = None
    inferred_value: dict[str, Any] | None = None
    rejected_reason: str | None = None

    @model_validator(mode="after")
    def validate_shape(self) -> "SemanticAssertionContract":
        if self.state == SemanticState.CANONICALIZED:
            if self.canonicalized_value is None or "semantic_code" not in self.canonicalized_value:
                raise ValueError("missing_semantic_code")
        if self.state == SemanticState.INFERRED and self.inferred_value is None:
            raise ValueError("missing_inferred_value")
        if self.state in {SemanticState.REJECTED, SemanticState.BLOCKED} and not self.rejected_reason:
            raise ValueError("missing_rejected_reason")
        return self


class ReviewTaskContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    semantic_assertion_ref: UUID
    reason: str
    priority: ReviewPriority

    @model_validator(mode="after")
    def validate_reason(self) -> "ReviewTaskContract":
        if not self.reason:
            raise ValueError("reason is required")
        return self


class LineageReferenceContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_name: str
    record_type: str
    record_id: str


class IngestRequestContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_type: str = "application/json"
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    artifact_metadata: dict[str, Any] = Field(default_factory=dict)
    content: dict[str, Any] | str
    canonical_id: str
    workflow_run_id: str
    batch_id: str
    schema_version: str = "v1"


class IngestResponseContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    envelope: dict[str, Any]
    version_metadata: dict[str, str] = Field(default_factory=dict)
    validation_outcome: str
    validation_reasons: list[str] = Field(default_factory=list)
    lineage_references: list[LineageReferenceContract] = Field(default_factory=list)


class VersionSummaryContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current: int
    latest_seen: int


class CanonicalRecordSummaryContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_id: str
    record_id: str
    version: VersionSummaryContract
    validation_outcome: str
    validation_reasons: list[str] = Field(default_factory=list)
    quality_summary: dict[str, Any] = Field(default_factory=dict)
    provenance_summary: dict[str, Any] = Field(default_factory=dict)
    lineage_links: dict[str, Any] = Field(default_factory=dict)
    version_metadata: dict[str, str] = Field(default_factory=dict)


class SemanticAssertionSummaryContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assertion_id: str
    assertion_version: int
    canonical_record_id: str
    state: str
    validation_outcome: str
    validation_reasons: list[str] = Field(default_factory=list)
    quality_summary: dict[str, Any] = Field(default_factory=dict)
    provenance_summary: dict[str, Any] = Field(default_factory=dict)
    lineage_links: dict[str, Any] = Field(default_factory=dict)
    version_metadata: dict[str, str] = Field(default_factory=dict)


class SourcePayloadContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SourceSummaryContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class WorkflowRunSummaryContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    run_version: int
    status: str
    workflow_metadata: dict[str, Any] = Field(default_factory=dict)
    version_metadata: dict[str, str] = Field(default_factory=dict)


class WorkflowRunsListContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflows: list[WorkflowRunSummaryContract] = Field(default_factory=list)
    pagination: dict[str, Any] = Field(default_factory=dict)


class ErrorContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    reason_code: str
    details: dict[str, Any] = Field(default_factory=dict)
