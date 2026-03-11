import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ast
from app.services.event_catalog import ALL_SUPPORTED_EVENT_TYPES, canonicalize_event_type


def iter_event_names() -> list[tuple[Path, int, str]]:
    results: list[tuple[Path, int, str]] = []
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append_event":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    results.append((path, node.lineno, node.args[0].value))
    return results


def main() -> int:
    invalid: list[str] = []
    for path, line, event_name in iter_event_names():
        canonical = canonicalize_event_type(event_name)
        if canonical not in ALL_SUPPORTED_EVENT_TYPES:
            invalid.append(f"{path.relative_to(ROOT)}:{line}: unknown event '{event_name}'")
    if invalid:
        print("Event-name linter failed:")
        for item in invalid:
            print(f" - {item}")
        return 1
    print("Event-name linter passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
