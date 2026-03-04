from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from app.services.contracts import ErrorContract, IngestRequestContract, IngestResponseContract, LineageReferenceContract
from app.services.errors import (
    ERROR_CODE_POLICY_DENIAL,
    ERROR_CODE_UNRESOLVED_MAPPING,
    ERROR_CODE_VALIDATION_REJECTION,
    CanonicalPromotionBlockedError,
    ParserFailureError,
    PolicyCheckFailedError,
    SchemaUnknownError,
    IdempotencyConflictError,
)
from app.services.ingest_service import IngestService
from app.services.runtime import get_ingest_service

router = APIRouter()


@router.post("/", response_model=IngestResponseContract)
def create_ingest_job(
    payload: IngestRequestContract,
    service: IngestService = Depends(get_ingest_service),
) -> IngestResponseContract:
    content_bytes = (
        json.dumps(payload.content).encode("utf-8")
        if isinstance(payload.content, dict)
        else payload.content.encode("utf-8")
    )
    source_metadata = {**payload.source_metadata, "artifact_metadata": payload.artifact_metadata}

    try:
        envelope = service.ingest(
            content_bytes,
            media_type=payload.media_type,
            source_metadata=source_metadata,
            canonical_id=payload.canonical_id,
            workflow_run_id=payload.workflow_run_id,
            batch_id=payload.batch_id,
            schema_version=payload.schema_version,
        )
    except (SchemaUnknownError, ParserFailureError) as exc:
        raise HTTPException(
            status_code=422,
            detail=ErrorContract(
                code=ERROR_CODE_VALIDATION_REJECTION,
                message="ingest request failed validation",
                reason_code=str(exc),
                details={"route": "/ingest/"},
            ).model_dump(mode="json"),
        ) from exc
    except IdempotencyConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=ErrorContract(
                code=ERROR_CODE_VALIDATION_REJECTION,
                message="ingest idempotency conflict",
                reason_code=str(exc),
                details={"route": "/ingest/"},
            ).model_dump(mode="json"),
        ) from exc
    except PolicyCheckFailedError as exc:
        raise HTTPException(
            status_code=403,
            detail=ErrorContract(
                code=ERROR_CODE_POLICY_DENIAL,
                message="ingest request denied by policy",
                reason_code=str(exc),
                details={"route": "/ingest/"},
            ).model_dump(mode="json"),
        ) from exc
    except CanonicalPromotionBlockedError as exc:
        raise HTTPException(
            status_code=409,
            detail=ErrorContract(
                code=ERROR_CODE_UNRESOLVED_MAPPING,
                message="canonical promotion blocked due to unresolved mapping",
                reason_code=exc.reason_code,
                details={"route": "/ingest/"},
            ).model_dump(mode="json"),
        ) from exc

    lineage_refs: list[LineageReferenceContract] = []
    for event in service.lineage_service.list_events_for_workflow(payload.workflow_run_id):
        for ref in [*event.input_refs, *event.output_refs]:
            lineage_refs.append(
                LineageReferenceContract(
                    event_name=event.event_name,
                    record_type=ref.record_type.value,
                    record_id=str(ref.record_id),
                )
            )

    return IngestResponseContract(
        status="queued",
        envelope={
            "raw_artifact_id": str(envelope.raw_artifact.id),
            "ingest_record_id": str(envelope.ingest_record.id),
            "canonical_record_id": str(envelope.canonical_record.id),
            "canonical_id": envelope.canonical_record.canonical_id,
        },
        version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
        validation_outcome=envelope.canonical_record.metadata.get("validation_outcome", "pass"),
        validation_reasons=list(envelope.canonical_record.metadata.get("validation_reasons", [])),
        lineage_references=lineage_refs,
    )
