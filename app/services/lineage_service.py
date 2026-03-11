from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from contextlib import contextmanager
from threading import Lock
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.common import RecordReference
from app.domain.enums import RecordType
from app.domain.lineage import LineageEvent
from app.persistence.models import LineageRecordModel
from app.persistence.repositories.lineage_repository import LineageRepository
from app.persistence.repositories.workflow_repository import WorkflowRepository
from app.services.errors import LineageCompletenessError, LineageEventTypeError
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
    ) -> LineageEvent:
        if event_name not in CRITICAL_LINEAGE_EVENT_TYPES and event_name.startswith(("workflow_run.", "review_task.", "semantic_assertion.")):
            raise LineageEventTypeError(f"unregistered_critical_lineage_event:{event_name}")
        event_metadata = dict(metadata or {})
        normalized_input_refs = list(input_refs or [])
        normalized_output_refs = list(output_refs or [])
        validate_runtime_contract(
            "base-event-envelope",
            {
                "event_name": event_name,
                "operation_name": operation_name,
                "operation_version": operation_version,
                "workflow_run_id": workflow_run_id,
                "metadata": event_metadata,
                "input_refs": [ref.model_dump(mode="json") for ref in normalized_input_refs],
                "output_refs": [ref.model_dump(mode="json") for ref in normalized_output_refs],
            },
        )
        event = LineageEvent(
            event_name=event_name,
            operation_name=operation_name,
            operation_version=operation_version,
            workflow_run_id=workflow_run_id,
            metadata=event_metadata,
            input_refs=normalized_input_refs,
            output_refs=normalized_output_refs,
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
            event_name=event_name,
            operation_name=operation_name,
            operation_version=operation_version,
            input_refs=[ref.model_dump(mode="json") for ref in event.input_refs],
            output_refs=[ref.model_dump(mode="json") for ref in event.output_refs],
            metadata=event.metadata,
        )
        self._session.flush()
        return event

    @contextmanager
    def enforce_completeness(self, *, action: str) -> Iterable[None]:
        start_idx = len(self.list_events())
        yield
        observed = [event.event_name for event in self.list_events()[start_idx:]]
        missing = validate_required_events(action, observed)
        if missing:
            raise LineageCompletenessError(f"missing_lineage_events:{action}:{','.join(missing)}")

    def _model_to_event(self, model: LineageRecordModel) -> LineageEvent:
        workflow_run_id = str(model.workflow_run.workflow_run_id)
        input_refs = [self._dict_to_ref(ref) for ref in model.input_refs]
        output_refs = [self._dict_to_ref(ref) for ref in model.output_refs]
        return LineageEvent(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.created_at,
            event_name=model.event_name,
            operation_name=model.operation_name,
            operation_version=model.operation_version,
            workflow_run_id=workflow_run_id,
            metadata=model.event_metadata,
            input_refs=input_refs,
            output_refs=output_refs,
        )

    @staticmethod
    def _dict_to_ref(value: dict[str, Any]) -> RecordReference:
        return RecordReference(record_type=RecordType(value["record_type"]), record_id=UUID(str(value["record_id"])))

    def list_events(self, *, event_prefix: str | None = None) -> list[LineageEvent]:
        if self._session is None:
            with self._lock:
                events = list(self._events)
            if event_prefix is None:
                return events
            return [event for event in events if event.event_name.startswith(event_prefix)]

        query = self._session.query(LineageRecordModel).join(LineageRecordModel.workflow_run).order_by(LineageRecordModel.created_at.asc())
        if event_prefix is not None:
            query = query.filter(LineageRecordModel.event_name.startswith(event_prefix))
        return [self._model_to_event(model) for model in query.all()]

    def list_events_for_workflow(self, workflow_run_id: str) -> list[LineageEvent]:
        if self._lineage_repository is None or self._workflow_repository is None:
            return [event for event in self._events if event.workflow_run_id == workflow_run_id]
        workflow_run = self._workflow_repository.get_by_workflow_id(workflow_run_id)
        if workflow_run is None:
            return []
        records = self._lineage_repository.list_for_workflow(workflow_run.id)
        return [self._model_to_event(record) for record in records]

    def list_events_for_entity(self, *, record_type: str, record_id: str) -> list[LineageEvent]:
        matched: list[LineageEvent] = []
        for event in self.list_events():
            refs = [*event.input_refs, *event.output_refs]
            if any(ref.record_type.value == record_type and str(ref.record_id) == record_id for ref in refs):
                matched.append(event)
        return matched

    def export_audit_bundle(self, *, workflow_run_id: str) -> dict[str, object]:
        events = self.list_events_for_workflow(workflow_run_id)
        if events:
            event_names = {event.event_name for event in events}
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
