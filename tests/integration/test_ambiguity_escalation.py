from uuid import UUID

from app.adapters.clinical_public_adapter import ClinicalPublicAdapter
from app.services.canonicalization_service import CanonicalizationService
from app.services.semantic_resolution_service import SemanticResolutionService


def test_ambiguous_mapping_creates_review_task() -> None:
    adapter = ClinicalPublicAdapter()
    canonical_service = CanonicalizationService()
    semantic_service = SemanticResolutionService()

    raw = {
        "participant_id": "SUB-44",
        "marker": "crp",
        "result_value": "5.2",
        "result_unit": "mg/L",
        "cohort": "trial-a",
    }

    ingest = canonical_service.ingest_from_payload(
        adapter.adapt(raw),
        source_record_ref=UUID("22222222-2222-2222-2222-222222222222"),
        batch_id="batch-2",
    )
    canonical = canonical_service.canonicalize(
        ingest,
        canonical_id="can-crp-1",
        workflow_run_id="wf-2",
    )

    assertion, review_task = semantic_service.resolve(canonical)

    assert assertion.state == "rejected"
    assert assertion.rejected_reason == "ambiguous_mapping:crp"
    assert review_task is not None
    assert review_task.reason == "ambiguous_mapping:crp"
    assert review_task.priority == "high"
