from app.domain.enums import ValidationOutcome
from app.services.validation_pipeline import ValidationPipeline


def test_validation_pipeline_outcomes_cover_requested_states() -> None:
    pipeline = ValidationPipeline()

    assert pipeline.validate_transport(payload=b"{}", media_type="application/json").outcome == ValidationOutcome.PASS
    assert pipeline.validate_transport(payload=b"x", media_type="text/plain").outcome == ValidationOutcome.PASS_WITH_WARNINGS
    assert pipeline.validate_transport(payload=b"", media_type="application/json").outcome == ValidationOutcome.REJECTED

    assert pipeline.validate_semantic_resolvability(analyte="crp", candidate_count=0).outcome == ValidationOutcome.QUARANTINED
    assert pipeline.validate_semantic_resolvability(analyte="crp", candidate_count=2).outcome == ValidationOutcome.REVIEW_REQUIRED
