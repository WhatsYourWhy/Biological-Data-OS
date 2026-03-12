from __future__ import annotations

import pytest

from app.services.event_catalog import canonicalize_event_type, is_deprecated_event_type
from app.services.lineage_service import LineageService
from app.services.schema_registry import validate_runtime_contract


def test_base_event_contract_requires_envelope_fields() -> None:
    with pytest.raises(Exception):
        validate_runtime_contract("base-event-envelope", {"event_type": "workflow_run.started"})


def test_lineage_service_emits_new_envelope() -> None:
    service = LineageService()
    event = service.append_event(
        "workflow_run.started",
        operation_name="ingest_service",
        operation_version="1.0.0",
        workflow_run_id="wf-1",
        tenant_id="tenant-1",
        correlation_id="corr-1",
        causation_id="cause-1",
        actor={"actor_id": "svc:ingest", "actor_type": "service"},
    )
    assert event.event_id
    assert event.event_type == "workflow_run.started"
    assert event.tenant_id == "tenant-1"
    assert event.actor.actor_id == "svc:ingest"


def test_event_alias_is_canonicalized() -> None:
    assert canonicalize_event_type("workflow_run.timed_out") == "workflow_run.timeout"


def test_event_alias_deprecation_is_exposed() -> None:
    assert is_deprecated_event_type("workflow_run.timed_out") is True
    assert is_deprecated_event_type("workflow_run.timeout") is False
