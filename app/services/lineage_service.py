from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from contextlib import contextmanager
from typing import Any

from app.domain.common import RecordReference
from app.domain.lineage import LineageEvent
from app.services.errors import LineageCompletenessError, LineageEventTypeError
from app.services.lineage_policy import CRITICAL_LINEAGE_EVENT_TYPES, validate_required_events


class LineageService:
    def __init__(self) -> None:
        self._events: list[LineageEvent] = []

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
        event = LineageEvent(
            event_name=event_name,
            operation_name=operation_name,
            operation_version=operation_version,
            workflow_run_id=workflow_run_id,
            metadata=dict(metadata or {}),
            input_refs=list(input_refs or []),
            output_refs=list(output_refs or []),
        )
        self._events.append(event)
        return event

    @contextmanager
    def enforce_completeness(self, *, action: str) -> Iterable[None]:
        start_idx = len(self._events)
        yield
        observed = [event.event_name for event in self._events[start_idx:]]
        missing = validate_required_events(action, observed)
        if missing:
            raise LineageCompletenessError(f"missing_lineage_events:{action}:{','.join(missing)}")

    def list_events(self, *, event_prefix: str | None = None) -> list[LineageEvent]:
        if event_prefix is None:
            return list(self._events)
        return [event for event in self._events if event.event_name.startswith(event_prefix)]

    def list_events_for_workflow(self, workflow_run_id: str) -> list[LineageEvent]:
        return [event for event in self._events if event.workflow_run_id == workflow_run_id]

    def list_events_for_entity(self, *, record_type: str, record_id: str) -> list[LineageEvent]:
        matched: list[LineageEvent] = []
        for event in self._events:
            refs = [*event.input_refs, *event.output_refs]
            if any(ref.record_type.value == record_type and str(ref.record_id) == record_id for ref in refs):
                matched.append(event)
        return matched

    def export_audit_bundle(self, *, workflow_run_id: str) -> dict[str, object]:
        events = self.list_events_for_workflow(workflow_run_id)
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
