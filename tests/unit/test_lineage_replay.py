from app.rules import RuleEngine, RuleSpec
from app.services.canonicalization_service import CanonicalizationService
from app.services.ingest_service import IngestService
from app.services.lineage_service import LineageService
from app.services.raw_store import RawStoreService


def test_replay_verification_succeeds_for_stable_rule_chain() -> None:
    lineage_service = LineageService()
    ingest_service = IngestService(raw_store=RawStoreService(), lineage_service=lineage_service)

    envelope = ingest_service.ingest(
        b'{"sample_id":"S-01","analyte":"Glu","value":100,"unit":"mg/dL"}',
        media_type="application/json",
        source_metadata={"source_system": "lims", "source_record_id": "S-01"},
        canonical_id="can-replay-ok",
        workflow_run_id="wf-replay-ok",
        batch_id="batch-replay-ok",
    )

    replay = envelope.canonical_record.metadata["replay_verification"]
    assert replay["matched"] is True
    assert replay["expected_hash"] == replay["replay_hash"]


def test_replay_verification_detects_drift_when_rule_chain_changes() -> None:
    lineage_service = LineageService()
    ingest_service = IngestService(raw_store=RawStoreService(), lineage_service=lineage_service)

    envelope = ingest_service.ingest(
        b'{"sample_id":"S-01","analyte":"Glu","value":100,"unit":"mg/dL"}',
        media_type="application/json",
        source_metadata={"source_system": "lims", "source_record_id": "S-01"},
        canonical_id="can-replay-drift",
        workflow_run_id="wf-replay-drift",
        batch_id="batch-replay-drift",
    )

    def drift_rule(payload: dict[str, object]) -> dict[str, object]:
        drifted = dict(payload)
        drifted["unit"] = "mmol/L"
        return drifted

    ingest_service.replay_service.canonicalization_service = CanonicalizationService(
        RuleEngine([RuleSpec("drift_rule", "2.0.0", drift_rule)])
    )

    replay = ingest_service.replay_service.verify(
        canonical_record=envelope.canonical_record,
        ingest_record=envelope.ingest_record,
        media_type="application/json",
    )

    assert replay.matched is False
    assert replay.drift_reason == "canonical_payload_mismatch"
