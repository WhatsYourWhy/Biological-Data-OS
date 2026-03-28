from __future__ import annotations

import json
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")
referencing = pytest.importorskip("referencing")
Draft202012Validator = jsonschema.Draft202012Validator
FormatChecker = jsonschema.FormatChecker
Registry = referencing.Registry
Resource = referencing.Resource

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_json(relative_path: str) -> dict:
    with (REPO_ROOT / relative_path).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _registry_for_known_schemas() -> Registry:
    schema_paths = [
        "schemas/canonical/object_families_v1.json",
        "schemas/canonical/base_envelope_v1.json",
        "schemas/events/base_envelope_v1.json",
        "schemas/events/workflow_run_started_v1.json",
        "schemas/api/ingest_request_v1.json",
        "schemas/api/ingest_response_v1.json",
    ]
    registry = Registry()
    for schema_path in schema_paths:
        schema = _load_json(schema_path)
        registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
    return registry


def _validate_fixture(schema_path: str, fixture_path: str, registry: Registry) -> None:
    schema = _load_json(schema_path)
    fixture = _load_json(fixture_path)
    validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(fixture), key=lambda err: err.path)
    assert not errors, f"fixture {fixture_path} failed {schema_path}: {[e.message for e in errors]}"


def test_representative_payload_fixtures_match_versioned_schemas() -> None:
    cases = [
        ("schemas/canonical/base_envelope_v1.json", "tests/fixtures/contracts/canonical_base_envelope_v1.json"),
        ("schemas/events/base_envelope_v1.json", "tests/fixtures/contracts/base_event_envelope_v1.json"),
        ("schemas/events/workflow_run_started_v1.json", "tests/fixtures/contracts/workflow_run_started_v1.json"),
        ("schemas/api/ingest_request_v1.json", "tests/fixtures/contracts/ingest_request_v1.json"),
        ("schemas/api/ingest_response_v1.json", "tests/fixtures/contracts/ingest_response_v1.json"),
    ]
    registry = _registry_for_known_schemas()

    for schema_path, fixture_path in cases:
        _validate_fixture(schema_path, fixture_path, registry)
