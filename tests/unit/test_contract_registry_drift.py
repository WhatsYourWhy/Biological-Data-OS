from __future__ import annotations

from pathlib import Path

from app.api.router import api_router
from app.services.lineage_policy import CRITICAL_LINEAGE_EVENT_TYPES
from app.services.schema_registry import RUNTIME_SCHEMA_MODELS, REPO_ROOT, load_authoritative_schema


def _table_rows(lines: list[str], heading: str) -> list[list[str]]:
    start = lines.index(heading)
    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if not line.strip():
            if rows:
                break
            continue
        if not line.startswith("|"):
            if rows:
                break
            continue
        if line.startswith("| ---"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows.append(cells)
    return rows[1:]  # drop table header row


def test_runtime_registry_schema_files_and_versions_are_consistent() -> None:
    for family, model in RUNTIME_SCHEMA_MODELS.items():
        metadata = model.model_config.get("json_schema_extra", {})
        schema_path = metadata["schema_path"]
        schema_version = metadata["schema_version"]
        schema = load_authoritative_schema(family)
        assert (REPO_ROOT / schema_path).exists()
        assert schema["x-schema-version"] == schema_version
        assert schema["x-schema-family"] == family


def test_runtime_models_match_authoritative_required_fields() -> None:
    for family, model in RUNTIME_SCHEMA_MODELS.items():
        runtime_required = set(model.model_json_schema().get("required", []))
        schema_required = set(load_authoritative_schema(family).get("required", []))
        assert runtime_required == schema_required


def test_contracts_index_endpoint_mapping_matches_router() -> None:
    content = Path("docs/contracts_index.md").read_text(encoding="utf-8").splitlines()
    endpoint_rows = _table_rows(content, "## Endpoint contracts")
    doc_endpoints = {row[0] for row in endpoint_rows}

    router_endpoints = {
        f"{','.join(sorted(route.methods - {'HEAD', 'OPTIONS'}))} {route.path}"
        for route in api_router.routes
        if getattr(route, "methods", None)
    }
    assert doc_endpoints == router_endpoints


def test_contracts_index_event_mapping_matches_lineage_policy() -> None:
    content = Path("docs/contracts_index.md").read_text(encoding="utf-8").splitlines()
    event_rows = _table_rows(content, "## Lineage event contracts")
    documented_events = {row[0] for row in event_rows}
    assert documented_events == set(CRITICAL_LINEAGE_EVENT_TYPES)


def test_contracts_index_runtime_model_table_matches_registry() -> None:
    content = Path("docs/contracts_index.md").read_text(encoding="utf-8").splitlines()
    model_rows = _table_rows(content, "## Runtime model registry")
    documented = {
        row[0]: {
            "runtime_model": row[1],
            "schema_version": row[2],
            "schema_path": row[3],
        }
        for row in model_rows
    }
    assert set(documented) == set(RUNTIME_SCHEMA_MODELS)

    for family, model in RUNTIME_SCHEMA_MODELS.items():
        metadata = model.model_config["json_schema_extra"]
        assert documented[family]["runtime_model"] == model.__name__
        assert documented[family]["schema_version"] == metadata["schema_version"]
        assert documented[family]["schema_path"] == metadata["schema_path"]
