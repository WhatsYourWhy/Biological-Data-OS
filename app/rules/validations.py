from __future__ import annotations

from typing import Any


def apply_validations(payload: dict[str, Any]) -> dict[str, Any]:
    updated = dict(payload)
    issues: list[str] = []

    if updated.get("analyte") in (None, ""):
        issues.append("missing_analyte")
    value = updated.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        issues.append("value_not_numeric")
    if updated.get("unit") in (None, ""):
        issues.append("missing_unit")

    updated["validation_issues"] = issues
    updated["is_valid"] = len(issues) == 0
    return updated
