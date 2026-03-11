from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


TARGETS = {
    "app/services/runtime.py": {
        "required_imports": {"app.services.interfaces"},
    },
    "app/services/ingest_service.py": {
        "required_imports": {"app.services.interfaces"},
        "forbidden_calls": {"lineage_service.append_event", "lineage_service.enforce_completeness"},
    },
    "app/services/pipeline_service.py": {
        "required_imports": {"app.services.interfaces"},
        "forbidden_calls": {"lineage_service.append_event", "lineage_service.enforce_completeness"},
    },
    "app/services/review_service.py": {
        "required_imports": {"app.services.interfaces"},
        "forbidden_calls": {"lineage_service.append_event", "lineage_service.enforce_completeness"},
    },
}


def _collect_imports(tree: ast.AST) -> set[str]:
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def _collect_call_paths(tree: ast.AST) -> set[str]:
    calls: set[str] = set()

    def _attr_path(node: ast.AST) -> str | None:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            prefix = _attr_path(node.value)
            if prefix is None:
                return None
            return f"{prefix}.{node.attr}"
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            path = _attr_path(node.func)
            if path:
                calls.add(path)
    return calls


def test_services_resolve_dependencies_via_interfaces_and_not_direct_lineage_calls() -> None:
    for rel_path, expectations in TARGETS.items():
        source_path = ROOT / rel_path
        tree = ast.parse(source_path.read_text(), filename=rel_path)
        imports = _collect_imports(tree)
        call_paths = _collect_call_paths(tree)

        for required_import in expectations.get("required_imports", set()):
            assert required_import in imports, f"{rel_path} missing interface import: {required_import}"

        for forbidden_call in expectations.get("forbidden_calls", set()):
            assert forbidden_call not in call_paths, f"{rel_path} bypasses trust plane with call: {forbidden_call}"
