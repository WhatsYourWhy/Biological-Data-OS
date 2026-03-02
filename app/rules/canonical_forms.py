from __future__ import annotations

from typing import Any


def apply_canonical_forms(payload: dict[str, Any]) -> dict[str, Any]:
    updated = dict(payload)
    analyte = updated.get("analyte", "unknown")
    unit = updated.get("unit", "")
    updated["canonical_code"] = f"lab.{analyte}.{unit}".strip(".")
    return updated
