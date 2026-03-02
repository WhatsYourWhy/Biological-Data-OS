import json
from uuid import UUID

import pytest

from app.domain.enums import SemanticState
from app.services.canonicalization_service import CanonicalizationService
from app.services.errors import CanonicalPromotionBlockedError, PolicyCheckFailedError
from app.services.ingest_service import IngestService
from app.services.lineage_service import LineageService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService


class DenyCanonicalPolicy:
    def evaluate_canonical_promotion(self, **_kwargs):
        from app.policy.evaluator import PolicyDecision, PolicyReasonCode

        return PolicyDecision(
            check_point="canonicalization.promotion",
            allowed=False,
            reason_code=PolicyReasonCode.REGULATED_OUTPUT_RESTRICTED,
            details={"reason": "test"},
        )


class DenySemanticPolicy:
    def evaluate_semantic_resolution(self, **_kwargs):
        from app.policy.evaluator import PolicyDecision, PolicyReasonCode

        return PolicyDecision(
            check_point="semantic_resolution.confidence",
            allowed=False,
            reason_code=PolicyReasonCode.CONFIDENCE_BELOW_THRESHOLD,
            details={"confidence": 0.0},
        )


class DenyReviewPolicy:
    def evaluate_review_resolution(self, **_kwargs):
        from app.policy.evaluator import PolicyDecision, PolicyReasonCode

        return PolicyDecision(
            check_point="review.resolution",
            allowed=False,
            reason_code=PolicyReasonCode.REVIEW_ACTOR_UNAUTHORIZED,
            details={"actor": "bad"},
        )


def test_canonicalization_policy_gate_blocks_state_transition() -> None:
    service = CanonicalizationService(policy_evaluator=DenyCanonicalPolicy())
    ingest_record = service.ingest_from_payload(
        {"sample_id": "S-1", "subject_id": "P-1", "analyte": "glu", "value": 1, "unit": "g/l"},
        source_record_ref=UUID("11111111-1111-1111-1111-111111111111"),
        batch_id="batch-1",
    )

    with pytest.raises(CanonicalPromotionBlockedError):
        service.canonicalize(ingest_record, canonical_id="can-1", workflow_run_id="wf-1")


def test_semantic_resolution_policy_gate_blocks_state_transition() -> None:
    ingest = IngestService()
    envelope = ingest.ingest(
        json.dumps({"sample_id": "S-1", "subject_id": "P-1", "analyte": "glucose", "value": 1, "unit": "g/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-a"},
        canonical_id="can-semantic-policy",
        workflow_run_id="wf-semantic-policy",
        batch_id="batch-1",
    )
    semantic = SemanticResolutionService(policy_evaluator=DenySemanticPolicy())

    assertion, review = semantic.resolve(envelope.canonical_record)

    assert assertion.state == SemanticState.BLOCKED
    assert assertion.rejected_reason == "policy_blocked:confidence_below_threshold"
    assert review is None


def test_review_resolution_policy_event_precedes_state_transition() -> None:
    lineage = LineageService()
    review = ReviewService(lineage_service=lineage)
    task = review.open_task(semantic_assertion_ref=UUID("11111111-1111-1111-1111-111111111111"), reason="manual")

    with pytest.raises(PolicyCheckFailedError):
        ReviewService(lineage_service=lineage, policy_evaluator=DenyReviewPolicy()).resolve_task(
            task.id,
            actor="reviewer:1",
            decision="rejected",
        )

    events = lineage.list_events()
    event_names = [event.event_name for event in events]

    assert "policy.review_resolution.evaluated" in event_names
    assert "review_task.resolved" not in event_names
    assert review.list_tasks()[0].status.value == "open"


def test_ingest_emits_required_policy_and_lineage_artifacts() -> None:
    lineage = LineageService()
    service = IngestService(lineage_service=lineage)

    service.ingest(
        json.dumps({"sample_id": "S-1", "subject_id": "P-1", "analyte": "glucose", "value": 1, "unit": "g/l"}).encode(),
        media_type="application/json",
        source_metadata={"source": "lab-a"},
        canonical_id="can-lineage-policy",
        workflow_run_id="wf-lineage-policy",
        batch_id="batch-1",
    )

    events = lineage.list_events_for_workflow("wf-lineage-policy")
    event_names = [event.event_name for event in events]

    assert "policy.ingest_access.evaluated" in event_names
    assert "canonical_record.created" in event_names
    canonical_event = next(event for event in events if event.event_name == "canonical_record.created")
    policy_decisions = canonical_event.metadata["transform_metadata"]["policy_decisions"]
    assert policy_decisions
    assert policy_decisions[0]["check_point"] == "canonicalization.promotion"
