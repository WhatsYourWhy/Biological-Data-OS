from __future__ import annotations

from app.adapters.base import AdapterInfo


class ClinicalPublicAdapter:
    """Adapter for clinical/public datasets with varying key names."""

    info = AdapterInfo(name="clinical_public", version="1.0.0")

    def adapt(self, raw_record: dict[str, object]) -> dict[str, object]:
        subject = raw_record.get("subject_id") or raw_record.get("participant_id")
        marker = raw_record.get("marker") or raw_record.get("biomarker")
        return {
            "source_type": "clinical_public",
            "subject_id": str(subject).strip() if subject is not None else None,
            "analyte": str(marker).strip().lower() if marker is not None else None,
            "value": float(raw_record["result_value"]),
            "unit": str(raw_record.get("result_unit", "")).strip(),
            "cohort": str(raw_record.get("cohort", "unknown")).strip().lower(),
        }
