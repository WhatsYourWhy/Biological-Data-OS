from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.services.event_catalog import ALL_SUPPORTED_EVENT_TYPES, canonicalize_event_type
from app.services.lineage_policy import CRITICAL_LINEAGE_EVENT_TYPES
from app.services.lineage_service import LineageService


ROOT = Path(__file__).resolve().parents[2]


def _emitted_critical_event_types() -> list[str]:
    found: set[str] = set()
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append_event":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    canonical = canonicalize_event_type(node.args[0].value)
                    if canonical in CRITICAL_LINEAGE_EVENT_TYPES:
                        found.add(canonical)
    return sorted(found)


EMITTED_CRITICAL_EVENTS = _emitted_critical_event_types()


@pytest.mark.parametrize("event_type", EMITTED_CRITICAL_EVENTS)
def test_emitted_critical_events_validate_base_envelope_contract(event_type: str) -> None:
    service = LineageService()
    event = service.append_event(
        event_type,
        operation_name="contract_test",
        operation_version="1.0.0",
        workflow_run_id="wf-contract",
        tenant_id="tenant-contract",
        correlation_id="corr-contract",
        causation_id=f"wf:contract:{event_type}",
        actor={"actor_id": "svc:contract", "actor_type": "service"},
    )
    assert event.event_type == event_type
    assert event.tenant_id == "tenant-contract"
    assert event.schema_version == "v1"


def test_every_emitted_critical_event_is_registered() -> None:
    assert EMITTED_CRITICAL_EVENTS
    assert set(EMITTED_CRITICAL_EVENTS).issubset(ALL_SUPPORTED_EVENT_TYPES)
