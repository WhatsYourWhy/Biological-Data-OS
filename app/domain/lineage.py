from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.common import OperationProvenance, RecordReference, TimestampedModel
from app.domain.enums import RecordType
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
    def operation_name(self) -> str:
        return str(self.payload.get("operation_name", ""))

    @property
    def operation_version(self) -> str:
        return str(self.payload.get("operation_version", ""))

    @staticmethod
    def _coerce_ref(ref: Any) -> RecordReference | None:
        try:
            if isinstance(ref, RecordReference):
                return ref
            if isinstance(ref, dict):
                return RecordReference(
                    record_type=RecordType(str(ref["record_type"])),
                    record_id=UUID(str(ref["record_id"])),
                )
            if hasattr(ref, "record_type") and hasattr(ref, "record_id"):
                return RecordReference(
                    record_type=RecordType(str(ref.record_type)),
                    record_id=UUID(str(ref.record_id)),
                )
        except (KeyError, TypeError, ValueError):
            return None
        return None

    def _normalized_refs(self, key: str) -> list[RecordReference]:
        refs: list[RecordReference] = []
        for ref in self.payload.get(key, []):
            coerced = self._coerce_ref(ref)
            if coerced is not None:
                refs.append(coerced)
        return refs

    @property
    def input_refs(self) -> list[RecordReference]:
        return self._normalized_refs("input_refs")

    @property
    def output_refs(self) -> list[RecordReference]:
        return self._normalized_refs("output_refs")

    def to_legacy_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "event_id": self.event_id,
            "event_name": self.event_name,
            "event_type": self.event_type,
            "schema_version": self.schema_version,
            "tenant_id": self.tenant_id,
            "correlation_id": self.correlation_id,
            "causation_id": self.causation_id,
            "actor": self.actor.model_dump(mode="json"),
            "operation_name": self.operation_name,
            "operation_version": self.operation_version,
            "workflow_run_id": self.workflow_run_id,
            "metadata": self.metadata,
            "input_refs": [ref.model_dump(mode="json") for ref in self.input_refs],
            "output_refs": [ref.model_dump(mode="json") for ref in self.output_refs],
            "occurred_at": self.occurred_at.isoformat(),
            "recorded_at": self.recorded_at.isoformat(),
        }
