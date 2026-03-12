import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.event_catalog import ALL_SUPPORTED_EVENT_TYPES, canonicalize_event_type

ENVELOPE_REQUIRED_FIELDS = {
    "event_id",
    "event_type",
    "schema_version",
    "tenant_id",
    "correlation_id",
    "causation_id",
    "actor",
    "occurred_at",
    "recorded_at",
    "payload",
}


def iter_append_event_calls() -> list[tuple[Path, int, str]]:
    results: list[tuple[Path, int, str]] = []
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append_event":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    results.append((path, node.lineno, node.args[0].value))
    return results


def iter_lineage_event_constructors() -> list[tuple[Path, int, set[str], bool]]:
    results: list[tuple[Path, int, set[str], bool]] = []
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Name) or node.func.id != "LineageEvent":
                continue
            kwargs = {kw.arg for kw in node.keywords if kw.arg}
            legacy = "event_name" in kwargs
            results.append((path, node.lineno, kwargs, legacy))
    return results


def main() -> int:
    issues: list[str] = []

    for path, line, event_name in iter_append_event_calls():
        canonical = canonicalize_event_type(event_name)
        if canonical not in ALL_SUPPORTED_EVENT_TYPES:
            issues.append(f"{path.relative_to(ROOT)}:{line}: unknown event '{event_name}'")

    for path, line, kwargs, legacy in iter_lineage_event_constructors():
        if legacy:
            continue
        missing = sorted(ENVELOPE_REQUIRED_FIELDS - kwargs)
        if missing:
            issues.append(
                f"{path.relative_to(ROOT)}:{line}: LineageEvent missing required envelope fields: {', '.join(missing)}"
            )

    if issues:
        print("Event lint failed:")
        for item in issues:
            print(f" - {item}")
        return 1

    print("Event lint passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
