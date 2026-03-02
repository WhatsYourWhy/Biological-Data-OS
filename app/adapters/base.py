from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class AdapterInfo:
    name: str
    version: str


class SourceAdapter(Protocol):
    """Protocol for deterministic source adapters."""

    info: AdapterInfo

    def adapt(self, raw_record: dict[str, Any]) -> dict[str, Any]:
        """Convert a source-native record into a deterministic ingest payload."""
