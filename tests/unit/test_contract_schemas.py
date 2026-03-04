from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.enums import RecordType, SemanticState
from app.domain.lineage import LineageEvent
from app.domain.common import RecordReference
from app.services.contracts import CanonicalRecordContract, SemanticAssertionContract
from app.services.contracts import (
    CanonicalRecordSummaryContract,
    ErrorContract,
    IngestResponseContract,
    LineageReferenceContract,
    SemanticAssertionSummaryContract,
    VersionSummaryContract,
)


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


def test_api_response_contracts_expose_validation_versions_and_lineage_fields() -> None:
    ingest_response = IngestResponseContract(
        status="queued",
        envelope={"canonical_id": "can-1"},
        version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
        validation_outcome="pass",
        validation_reasons=[],
        lineage_references=[
            LineageReferenceContract(event_name="canonical_record.created", record_type="canonical", record_id="abc")
        ],
    )
    assert ingest_response.validation_outcome == "pass"
    assert ingest_response.lineage_references[0].event_name == "canonical_record.created"

    canonical_summary = CanonicalRecordSummaryContract(
        canonical_id="can-1",
        record_id="rid-1",
        version=VersionSummaryContract(current=2, latest_seen=2),
        validation_outcome="pass_with_warnings",
        validation_reasons=["value_outside_reference_range"],
        quality_summary={"missing_fields": []},
        provenance_summary={"resolver_version": "resolver-2"},
        lineage_links={"workflow_run_id": "wf-22"},
        version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
    )
    assert canonical_summary.version.current == 2

    assertion_summary = SemanticAssertionSummaryContract(
        assertion_id="assertion-1",
        assertion_version=3,
        canonical_record_id="rid-1",
        state=SemanticState.CANONICALIZED.value,
        validation_outcome="pass",
        validation_reasons=[],
        quality_summary={"validation_stages": []},
        provenance_summary={"ontology_version": "loinc-2026-01"},
        lineage_links={"canonical_record_id": "rid-1"},
        version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
    )
    assert assertion_summary.assertion_version == 3


def test_typed_error_contract_captures_reason_codes() -> None:
    error = ErrorContract(
        code="validation_rejection",
        message="ingest request failed validation",
        reason_code="unsupported_schema:v2",
        details={"route": "/ingest/"},
    )

    assert error.code == "validation_rejection"
    assert error.reason_code.startswith("unsupported_schema")
