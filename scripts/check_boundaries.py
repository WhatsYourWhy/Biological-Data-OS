from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CONTROL_PLANE_PATHS = (
    ROOT / "app" / "agents",
    ROOT / "app" / "services" / "pipeline_service.py",
    ROOT / "app" / "api" / "routes" / "workflows.py",
)

FORBIDDEN_TRUST_BYPASS_IMPORTS = (
    "app.policy",
    "app.services.lineage_service",
)

FORBIDDEN_CANONICAL_WRITE_IMPORTS = (
    "app.persistence.repositories.canonical_repository",
    "app.persistence.models",
)


@dataclass(frozen=True)
class Violation:
    file: Path
    line: int
    message: str


def _iter_python_files() -> list[Path]:
    files: list[Path] = []
    for candidate in CONTROL_PLANE_PATHS:
        if candidate.is_file():
            files.append(candidate)
            continue
        files.extend(sorted(path for path in candidate.rglob("*.py")))
    return files


def _import_name(node: ast.AST) -> list[tuple[str, int]]:
    names: list[tuple[str, int]] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            names.append((alias.name, node.lineno))
    elif isinstance(node, ast.ImportFrom) and node.module:
        names.append((node.module, node.lineno))
    return names


def run() -> list[Violation]:
    violations: list[Violation] = []
    for file_path in _iter_python_files():
        tree = ast.parse(file_path.read_text(), filename=str(file_path))
        for node in ast.walk(tree):
            for imported, lineno in _import_name(node):
                if imported.startswith(FORBIDDEN_TRUST_BYPASS_IMPORTS):
                    violations.append(
                        Violation(
                            file=file_path,
                            line=lineno,
                            message=f"control-plane trust bypass import forbidden: {imported}",
                        )
                    )
                if imported.startswith(FORBIDDEN_CANONICAL_WRITE_IMPORTS):
                    violations.append(
                        Violation(
                            file=file_path,
                            line=lineno,
                            message=f"control-plane canonical write import forbidden: {imported}",
                        )
                    )
    return violations


if __name__ == "__main__":
    found = run()
    if found:
        for violation in found:
            rel = violation.file.relative_to(ROOT)
            print(f"{rel}:{violation.line}: {violation.message}")
        raise SystemExit(1)
    print("boundary checks passed")
