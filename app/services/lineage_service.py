from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.domain.common import RecordReference
from app.domain.lineage import LineageEvent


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

    def list_events(self, *, event_prefix: str | None = None) -> list[LineageEvent]:
        if event_prefix is None:
            return list(self._events)
        return [event for event in self._events if event.event_name.startswith(event_prefix)]
