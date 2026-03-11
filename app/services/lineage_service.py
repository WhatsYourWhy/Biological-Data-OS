from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.domain.common import RecordReference
from app.domain.enums import RecordType
from app.domain.lineage import EventActor, LineageEvent
from app.persistence.models import LineageRecordModel
from app.persistence.repositories.lineage_repository import LineageRepository
from app.persistence.repositories.workflow_repository import WorkflowRepository
from app.services.errors import LineageCompletenessError, LineageEventTypeError
from app.services.event_catalog import ALL_SUPPORTED_EVENT_TYPES, canonicalize_event_type
from app.services.lineage_policy import CRITICAL_LINEAGE_EVENT_TYPES, validate_required_events
from app.services.schema_registry import validate_runtime_contract


class LineageService:
    def __init__(self, session: Session | None = None) -> None:
        self._events: list[LineageEvent] = []
        self._lock = Lock()
        self._session = session
        self._lineage_repository = LineageRepository(session) if session is not None else None
        self._workflow_repository = WorkflowRepository(session) if session is not None else None

    def append_event(
        self,
        event_name: str,
        *,
        operation_name: str,
        operation_version: str,
        workflow_run_id: str,
        metadata: dict[str, Any] | None = None,
        input_refs: Iterable[RecordReference] | None = None,
        output_refs: Iterable[RecordReference] | None = None,
        tenant_id: str = "default",
        actor: dict[str, str] | None = None,
        correlation_id: str | None = None,
        causation_id: str | None = None,
    ) -> LineageEvent:
        canonical_event_type = canonicalize_event_type(event_name)
        if (
            canonical_event_type not in CRITICAL_LINEAGE_EVENT_TYPES
            and canonical_event_type.startswith(("workflow_run.", "review_task.", "semantic_assertion."))
        ):
            raise LineageEventTypeError(f"unregistered_critical_lineage_event:{canonical_event_type}")
        if canonical_event_type not in ALL_SUPPORTED_EVENT_TYPES and canonical_event_type.startswith(("workflow_run.", "review_task.", "semantic_assertion.", "policy.", "ingest.", "canonical_record.")):
            raise LineageEventTypeError(f"unregistered_lineage_event:{canonical_event_type}")

        event_metadata = dict(metadata or {})
        normalized_input_refs = list(input_refs or [])
        normalized_output_refs = list(output_refs or [])
        occurred_at = datetime.now(UTC)
        event_actor = EventActor(**(actor or {"actor_id": event_metadata.get("actor", operation_name), "actor_type": "service"}))
        resolved_correlation = correlation_id or workflow_run_id
        resolved_causation = causation_id or str(event_metadata.get("causation_id") or f"wf:{workflow_run_id}:{canonical_event_type}")
        envelope_payload = {
            "operation_name": operation_name,
            "operation_version": operation_version,
            "workflow_run_id": workflow_run_id,
            "metadata": event_metadata,
            "input_refs": normalized_input_refs,
            "output_refs": normalized_output_refs,
        }
        serializable_payload = {
            **envelope_payload,
            "input_refs": [ref.model_dump(mode="json") for ref in normalized_input_refs],
            "output_refs": [ref.model_dump(mode="json") for ref in normalized_output_refs],
        }
        validate_runtime_contract(
            "base-event-envelope",
            {
                "event_id": str(uuid4()),
                "event_type": canonical_event_type,
                "schema_version": "v1",
                "tenant_id": tenant_id,
                "correlation_id": resolved_correlation,
                "causation_id": resolved_causation,
                "actor": event_actor.model_dump(mode="json"),
                "occurred_at": occurred_at.isoformat(),
                "recorded_at": occurred_at.isoformat(),
                "payload": serializable_payload,
            },
        )
        event = LineageEvent(
            event_id=str(uuid4()),
            event_type=canonical_event_type,
            schema_version="v1",
            tenant_id=tenant_id,
            correlation_id=resolved_correlation,
            causation_id=resolved_causation,
            actor=event_actor,
            occurred_at=occurred_at,
            recorded_at=datetime.now(UTC),
            payload=envelope_payload,
        )
        if self._lineage_repository is None or self._workflow_repository is None:
            with self._lock:
                self._events.append(event)
            return event

        workflow_run = self._workflow_repository.get_by_workflow_id(workflow_run_id)
        if workflow_run is None:
            workflow_run = self._workflow_repository.create_run(workflow_run_id=workflow_run_id, status="active")
        self._lineage_repository.append_event(
            workflow_run_id=workflow_run.id,
            event_name=event.event_type,
            operation_name=operation_name,
            operation_version=operation_version,
            input_refs=[ref.model_dump(mode="json") for ref in normalized_input_refs],
            output_refs=[ref.model_dump(mode="json") for ref in normalized_output_refs],
            metadata={
                **event_metadata,
                "event_id": event.event_id,
                "schema_version": event.schema_version,
                "tenant_id": event.tenant_id,
                "correlation_id": event.correlation_id,
                "causation_id": event.causation_id,
                "actor": event.actor.model_dump(mode="json"),
                "occurred_at": event.occurred_at.isoformat(),
                "recorded_at": event.recorded_at.isoformat(),
            },
        )
        self._session.flush()
        return event

    @contextmanager
    def enforce_completeness(self, *, action: str) -> Iterable[None]:
        start_idx = len(self.list_events())
        yield
        observed = [event.event_type for event in self.list_events()[start_idx:]]
        missing = validate_required_events(action, observed)
        if missing:
            raise LineageCompletenessError(f"missing_lineage_events:{action}:{','.join(missing)}")

    def _model_to_event(self, model: LineageRecordModel) -> LineageEvent:
        workflow_run_id = str(model.workflow_run.workflow_run_id)
        input_refs = [self._dict_to_ref(ref) for ref in model.input_refs]
        output_refs = [self._dict_to_ref(ref) for ref in model.output_refs]
        metadata = dict(model.event_metadata)
        actor = self._normalize_actor(metadata.get("actor"), default_actor_id=model.operation_name)
        return LineageEvent(
            event_id=str(metadata.get("event_id") or model.id),
            event_type=canonicalize_event_type(model.event_name),
            schema_version=str(metadata.get("schema_version") or "v1"),
            tenant_id=str(metadata.get("tenant_id") or "default"),
            correlation_id=str(metadata.get("correlation_id") or workflow_run_id),
            causation_id=str(metadata.get("causation_id") or f"wf:{workflow_run_id}:{model.event_name}"),
            actor=actor,
            occurred_at=datetime.fromisoformat(str(metadata.get("occurred_at") or model.created_at.isoformat())),
            recorded_at=datetime.fromisoformat(str(metadata.get("recorded_at") or model.created_at.isoformat())),
            payload={
                "operation_name": model.operation_name,
                "operation_version": model.operation_version,
                "workflow_run_id": workflow_run_id,
                "metadata": metadata,
                "input_refs": input_refs,
                "output_refs": output_refs,
            },
        )

    @staticmethod
    def _dict_to_ref(value: dict[str, Any]) -> RecordReference:
        return RecordReference(record_type=RecordType(value["record_type"]), record_id=UUID(str(value["record_id"])))

    @staticmethod
    def _normalize_actor(actor: Any, *, default_actor_id: str) -> EventActor:
        if isinstance(actor, EventActor):
            return actor
        if isinstance(actor, dict):
            return EventActor(
                actor_id=str(actor.get("actor_id") or actor.get("id") or default_actor_id),
                actor_type=str(actor.get("actor_type") or "service"),
            )
        if actor:
            return EventActor(actor_id=str(actor), actor_type="service")
        return EventActor(actor_id=default_actor_id, actor_type="service")

    def list_events(self, *, event_prefix: str | None = None) -> list[LineageEvent]:
        if self._session is None:
            with self._lock:
                events = list(self._events)
            if event_prefix is None:
                return events
            return [event for event in events if event.event_type.startswith(event_prefix)]

        query = self._session.query(LineageRecordModel).join(LineageRecordModel.workflow_run).order_by(LineageRecordModel.created_at.asc())
        if event_prefix is not None:
            query = query.filter(LineageRecordModel.event_name.startswith(event_prefix))
        return [self._model_to_event(model) for model in query.all()]

    def list_events_for_workflow(self, workflow_run_id: str) -> list[LineageEvent]:
        if self._lineage_repository is None or self._workflow_repository is None:
            return [event for event in self._events if event.payload["workflow_run_id"] == workflow_run_id]
        workflow_run = self._workflow_repository.get_by_workflow_id(workflow_run_id)
        if workflow_run is None:
            return []
        records = self._lineage_repository.list_for_workflow(workflow_run.id)
        return [self._model_to_event(record) for record in records]

    def list_events_for_entity(self, *, record_type: str, record_id: str) -> list[LineageEvent]:
        matched: list[LineageEvent] = []
        for event in self.list_events():
            refs = [*event.payload.get("input_refs", []), *event.payload.get("output_refs", [])]
            def _matches(ref: Any) -> bool:
                if isinstance(ref, dict):
                    return str(ref.get("record_type")) == record_type and str(ref.get("record_id")) == record_id
                return ref.record_type.value == record_type and str(ref.record_id) == record_id
            if any(_matches(ref) for ref in refs):
                matched.append(event)
        return matched

    def export_audit_bundle(self, *, workflow_run_id: str) -> dict[str, object]:
        events = self.list_events_for_workflow(workflow_run_id)
        if events:
            event_names = {event.event_type for event in events}
            has_terminal = bool(event_names.intersection({"workflow_run.completed", "workflow_run.failed", "workflow_run.blocked"}))
            missing: list[str] = []
            if "workflow_run.started" not in event_names:
                missing.append("workflow_run.started")
            if not has_terminal:
                missing.append("workflow_run.completed|workflow_run.failed|workflow_run.blocked")
            if missing:
                raise LineageCompletenessError(
                    f"missing_lineage_events:audit_export:{','.join(missing)}"
                )

        chained: list[dict[str, Any]] = []
        previous_hash = "GENESIS"
        for event in events:
            payload = {
                "event": event.model_dump(mode="json"),
                "previous_hash": previous_hash,
            }
            encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
            current_hash = hashlib.sha256(encoded).hexdigest()
            chained.append({**payload, "event_hash": current_hash})
            previous_hash = current_hash

        return {
            "workflow_run_id": workflow_run_id,
            "hash_algorithm": "sha256",
            "events": chained,
            "final_hash": previous_hash,
            "event_count": len(chained),
        }
