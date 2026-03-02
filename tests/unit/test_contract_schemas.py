from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.enums import RecordType, SemanticState
from app.domain.lineage import LineageEvent
from app.domain.common import RecordReference
from app.services.contracts import CanonicalRecordContract, SemanticAssertionContract


def test_canonical_record_contract_accepts_required_schema() -> None:
    contract = CanonicalRecordContract(
        canonical_id="can-1",
        ingest_record_ref=uuid4(),
        canonical_payload={"sample_id": "S-1", "analyte": "glucose", "value": 1.0, "unit": "g/l"},
    )

    assert contract.canonical_payload["analyte"] == "glucose"


def test_canonical_record_contract_rejects_missing_required_payload_fields() -> None:
    with pytest.raises(ValidationError):
        CanonicalRecordContract(
            canonical_id="can-1",
            ingest_record_ref=uuid4(),
            canonical_payload={"sample_id": "S-1", "analyte": "glucose", "value": 1.0},
        )


def test_semantic_assertion_contract_requires_state_specific_fields() -> None:
    with pytest.raises(ValidationError):
        SemanticAssertionContract(
            canonical_record_ref=uuid4(),
            state=SemanticState.CANONICALIZED,
            asserted_value={"analyte": "glucose"},
            canonicalized_value={"code": "LOINC:2345-7"},
        )

    contract = SemanticAssertionContract(
        canonical_record_ref=uuid4(),
        state=SemanticState.CANONICALIZED,
        asserted_value={"analyte": "glucose"},
        canonicalized_value={"semantic_code": "LOINC:2345-7"},
    )

    assert contract.canonicalized_value == {"semantic_code": "LOINC:2345-7"}


def test_lineage_event_envelope_captures_operation_provenance() -> None:
    event = LineageEvent(
        event_name="semantic_assertion.created",
        operation_name="resolve_semantics",
        operation_version="1.0.0",
        workflow_run_id="wf-1",
        metadata={"stage": "semantic"},
        input_refs=[RecordReference(record_type=RecordType.CANONICAL, record_id=uuid4())],
        output_refs=[RecordReference(record_type=RecordType.SEMANTIC, record_id=uuid4())],
    )

    assert event.provenance is not None
    assert event.provenance.operation_name == "resolve_semantics"
    assert event.workflow_run_id == "wf-1"
