from __future__ import annotations

import ast
from pathlib import Path

from scripts.check_boundaries import ROOT, run


def test_control_plane_cannot_bypass_trust_plane() -> None:
    assert run() == []


def test_orchestration_layers_do_not_write_canonical_truth_directly() -> None:
    disallowed = []
    targets = [
        ROOT / "app" / "services" / "pipeline_service.py",
        ROOT / "app" / "api" / "routes" / "workflows.py",
    ]
    for target in targets:
        tree = ast.parse(target.read_text(), filename=str(target))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports = [node.module]
            else:
                continue
            if any(name.startswith("app.persistence.repositories.canonical_repository") for name in imports):
                disallowed.append((target, node.lineno, imports))

    assert disallowed == []
