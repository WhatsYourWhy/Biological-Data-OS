from __future__ import annotations


def require_non_empty(value: str, *, field_name: str) -> str:
    if not value or not value.strip():
        raise ValueError(f"{field_name}_must_be_non_empty")
    return value
