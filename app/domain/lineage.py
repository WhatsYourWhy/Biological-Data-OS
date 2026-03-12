from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.common import OperationProvenance, TimestampedModel
from app.services.event_catalog import canonicalize_event_type


class EventActor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    actor_type: str = Field(default="service", min_length=1)


class LineageEvent(TimestampedModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    event_type: str = Field(min_length=1)
    schema_version: str = Field(default="v1", min_length=1)
    tenant_id: str = Field(default="default", min_length=1)
    correlation_id: str = Field(min_length=1)
    causation_id: str = Field(min_length=1)
    actor: EventActor = Field(default_factory=lambda: EventActor(actor_id="system", actor_type="service"))
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    payload: dict[str, Any] = Field(default_factory=dict)
    provenance: OperationProvenance | None = None

    @model_validator(mode="before")
    @classmethod
    def _from_legacy(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        if "event_type" in values:
            return values
        event_name = str(values.get("event_name", ""))
        workflow_run_id = str(values.get("workflow_run_id", ""))
        operation_name = str(values.get("operation_name", ""))
        metadata = dict(values.get("metadata") or {})
        return {
            "event_type": event_name,
            "tenant_id": str(metadata.get("tenant_id", "default")),
            "correlation_id": str(metadata.get("correlation_id", workflow_run_id)),
            "causation_id": str(metadata.get("causation_id", f"wf:{workflow_run_id}:{event_name}")),
            "actor": {
                "actor_id": str(metadata.get("actor", operation_name or "system")),
                "actor_type": "service",
            },
            "payload": {
                "operation_name": operation_name,
                "operation_version": str(values.get("operation_version", "")),
                "workflow_run_id": workflow_run_id,
                "metadata": metadata,
                "input_refs": list(values.get("input_refs") or []),
                "output_refs": list(values.get("output_refs") or []),
            },
        }

    def model_post_init(self, __context: Any) -> None:
        self.event_type = canonicalize_event_type(self.event_type)
        if self.provenance is None:
            self.provenance = OperationProvenance(
                operation_name=str(self.payload.get("operation_name", "")),
                operation_version=str(self.payload.get("operation_version", "")),
                workflow_run_id=str(self.payload.get("workflow_run_id", "")),
                metadata=dict(self.payload.get("metadata", {})),
            )

    @property
    def event_name(self) -> str:
        return self.event_type

    @property
    def workflow_run_id(self) -> str:
        return str(self.payload.get("workflow_run_id", ""))

    @property
    def metadata(self) -> dict[str, Any]:
        return dict(self.payload.get("metadata", {}))

    @property
    def input_refs(self) -> list[Any]:
        return list(self.payload.get("input_refs", []))

    @property
    def output_refs(self) -> list[Any]:
        return list(self.payload.get("output_refs", []))
