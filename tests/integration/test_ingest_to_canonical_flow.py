from uuid import UUID

from app.adapters.csv_assay_adapter import CsvAssayAdapter
from app.services.canonicalization_service import CanonicalizationService


def test_deterministic_replay_ingest_to_canonical() -> None:
    adapter = CsvAssayAdapter()
    service = CanonicalizationService()

    raw = {
        "sample_id": "S-001",
        "analyte": "Glu",
        "value": "100",
        "unit": "mg/dl",
        "subject_id": "P-001",
    }
    normalized_payload = adapter.adapt(raw)

    ingest_one = service.ingest_from_payload(
        normalized_payload,
        source_record_ref=UUID("11111111-1111-1111-1111-111111111111"),
        batch_id="batch-1",
    )
    ingest_two = service.ingest_from_payload(
        normalized_payload,
        source_record_ref=UUID("11111111-1111-1111-1111-111111111111"),
        batch_id="batch-1",
    )

    canonical_one = service.canonicalize(
        ingest_one,
        canonical_id="can-1",
        workflow_run_id="wf-1",
    )
    canonical_two = service.canonicalize(
        ingest_two,
        canonical_id="can-2",
        workflow_run_id="wf-1",
    )

    assert canonical_one.canonical_payload == canonical_two.canonical_payload
    assert canonical_one.metadata["rule_execution"] == canonical_two.metadata["rule_execution"]
    assert canonical_one.canonical_payload["analyte"] == "glucose"
    assert canonical_one.canonical_payload["unit"] == "g/l"
    assert canonical_one.canonical_payload["value"] == 1.0
