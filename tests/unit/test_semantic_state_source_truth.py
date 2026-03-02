from uuid import UUID

from app.adapters.clinical_public_adapter import ClinicalPublicAdapter
from app.services.canonicalization_service import CanonicalizationService
from app.services.semantic_resolution_service import SemanticResolutionService


def test_semantic_resolution_preserves_asserted_source_truth_on_canonicalized_and_inferred() -> None:
    adapter = ClinicalPublicAdapter()
    canonical_service = CanonicalizationService()

    raw = {
        "participant_id": "SUB-44",
        "marker": "glu",
        "result_value": "5.2",
        "result_unit": "mg/dL",
        "cohort": "trial-a",
    }
    adapted = adapter.adapt(raw)
    ingest = canonical_service.ingest_from_payload(
        adapted,
        source_record_ref=UUID("22222222-2222-2222-2222-222222222222"),
        batch_id="batch-2",
    )
    canonical = canonical_service.canonicalize(ingest, canonical_id="can-glu-1", workflow_run_id="wf-2")

    deterministic = SemanticResolutionService(term_index={"glucose": ["LOINC:2345-7"]})
    canonicalized_assertion, _ = deterministic.resolve(canonical)
    assert canonicalized_assertion.state == "canonicalized"
    assert canonicalized_assertion.asserted_value == canonical.canonical_payload

    inferred = SemanticResolutionService(term_index={"unused": []}, ranked_mapper=lambda _payload: ["LOINC:2345-7"])
    inferred_assertion, _ = inferred.resolve(canonical)
    assert inferred_assertion.state == "inferred"
    assert inferred_assertion.asserted_value == canonical.canonical_payload
