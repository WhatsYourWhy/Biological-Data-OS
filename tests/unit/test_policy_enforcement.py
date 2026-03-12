import json
from uuid import UUID

import pytest

from app.services.errors import CanonicalPromotionBlockedError, PolicyCheckFailedError
from app.services.ingest_service import IngestService
from app.domain.enums import ReviewType
from app.services.review_service import ReviewService


def test_ingest_access_policy_denied() -> None:
    service = IngestService()

    with pytest.raises(PolicyCheckFailedError):
        service.ingest(
            json.dumps({"sample_id": "S-1", "subject_id": "P-1", "analyte": "glucose", "value": 1, "unit": "g/l"}).encode(),
            media_type="application/json",
            source_metadata={"source": "lab-a", "access_denied": True},
            canonical_id="can-1",
            workflow_run_id="wf-policy-deny",
            batch_id="batch-1",
        )


def test_canonical_promotion_blocked_reason_code() -> None:
    service = IngestService()

    with pytest.raises(CanonicalPromotionBlockedError) as exc:
        service.ingest(
            json.dumps(
                {
                    "sample_id": "S-2",
                    "subject_id": "P-2",
                    "analyte": "glucose",
                    "value": 1,
                    "unit": "g/l",
                    "ssn": "123-45-6789",
                }
            ).encode(),
            media_type="application/json",
            source_metadata={"source": "lab-a"},
            canonical_id="can-2",
            workflow_run_id="wf-policy-canonical",
            batch_id="batch-1",
        )

    assert exc.value.reason_code == "regulated_output_restricted"


def test_review_resolution_policy_actor_validation() -> None:
    service = ReviewService()
    task = service.open_task(semantic_assertion_ref=UUID("11111111-1111-1111-1111-111111111111"), reason="manual")

    with pytest.raises(PolicyCheckFailedError):
        service.resolve_task(task.id, actor="analyst:1", decision="approved")


def test_ingest_access_policy_denied_for_cross_tenant() -> None:
    service = IngestService()

    with pytest.raises(PolicyCheckFailedError, match="tenant_mismatch"):
        service.ingest(
            json.dumps({"sample_id": "S-8", "subject_id": "P-8", "analyte": "glucose", "value": 1, "unit": "g/l"}).encode(),
            media_type="application/json",
            source_metadata={"source": "lab-a", "tenant_id": "tenant-a", "actor": "user:1", "actor_tenant_id": "tenant-b"},
            canonical_id="can-8",
            workflow_run_id="wf-policy-cross-tenant",
            batch_id="batch-1",
        )


def test_review_resolution_context_denied_for_unrecognized_tier() -> None:
    service = ReviewService()
    task = service.open_task(semantic_assertion_ref=UUID("11111111-1111-1111-1111-111111111111"), reason="manual")

    with pytest.raises(PolicyCheckFailedError, match="context_of_use_denied"):
        service.resolve_task(
            task.id,
            actor="reviewer:1",
            decision="approved",
            tenant_id="tenant-a",
            data_policy_tier="sensitive",
        )


def test_inferred_promotion_approval_requires_review_record_artifacts() -> None:
    service = ReviewService()
    task = service.open_task(
        semantic_assertion_ref=UUID("33333333-3333-3333-3333-333333333333"),
        reason="escalation_trigger:sensitive_join",
        review_type=ReviewType.INFERRED_PROMOTION,
    )

    with pytest.raises(PolicyCheckFailedError, match="review_record_required"):
        service.resolve_task(task.id, actor="reviewer:1", decision="approved")


def test_ambiguous_mapping_approval_requires_review_record_artifacts() -> None:
    service = ReviewService()
    task = service.open_task(
        semantic_assertion_ref=UUID("44444444-4444-4444-4444-444444444444"),
        reason="ambiguous_mapping:crp",
        review_type=ReviewType.SEMANTIC_MAPPING,
        reason_codes=["ambiguous_mapping"],
    )

    with pytest.raises(PolicyCheckFailedError, match="review_record_required"):
        service.resolve_task(task.id, actor="reviewer:1", decision="approved")
