from __future__ import annotations

from typing import Any

from app.adapters.base import AdapterInfo


class CsvAssayAdapter:
    info = AdapterInfo(name="csv_assay", version="1.0.0")

    def adapt(self, raw_record: dict[str, Any]) -> dict[str, Any]:
        return {
            "source_type": "assay_csv",
            "sample_id": str(raw_record["sample_id"]).strip(),
            "analyte": str(raw_record["analyte"]).strip().lower(),
            "value": float(raw_record["value"]),
            "unit": str(raw_record["unit"]).strip(),
            "subject_id": str(raw_record.get("subject_id", "")).strip() or None,
        }
