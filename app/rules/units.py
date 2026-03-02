from __future__ import annotations

from typing import Any

UNIT_ALIASES = {
    "mg/dl": "g/l",
    "mg/L": "g/l",
}

UNIT_FACTORS = {
    ("mg/dl", "g/l"): 0.01,
    ("mg/l", "g/l"): 0.001,
}


# deterministic versioned transform
def normalize_units(payload: dict[str, Any]) -> dict[str, Any]:
    updated = dict(payload)
    unit = str(updated.get("unit", "")).strip().lower()
    value = updated.get("value")

    canonical_unit = UNIT_ALIASES.get(unit, unit)
    if unit != canonical_unit and isinstance(value, (int, float)):
        factor = UNIT_FACTORS.get((unit, canonical_unit), 1.0)
        updated["value"] = round(float(value) * factor, 6)
    updated["unit"] = canonical_unit
    return updated
