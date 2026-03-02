import json
from uuid import UUID

import pytest

from app.services.errors import CanonicalPromotionBlockedError, PolicyCheckFailedError
from app.services.ingest_service import IngestService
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
