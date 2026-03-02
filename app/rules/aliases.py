from __future__ import annotations

from typing import Any

ANALYTE_ALIASES = {
    "glucose fasting": "glucose",
    "glu": "glucose",
    "hba1c": "hemoglobin_a1c",
}


def normalize_aliases(payload: dict[str, Any]) -> dict[str, Any]:
    updated = dict(payload)
    analyte = updated.get("analyte")
    if isinstance(analyte, str):
        normalized = analyte.strip().lower()
        updated["analyte"] = ANALYTE_ALIASES.get(normalized, normalized)
    return updated
