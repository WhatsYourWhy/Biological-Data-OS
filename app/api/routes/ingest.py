from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from app.services.contracts import IngestRequestContract, IngestResponseContract, LineageReferenceContract
from app.services.errors import CanonicalPromotionBlockedError, ParserFailureError, PolicyCheckFailedError, SchemaUnknownError
from app.services.ingest_service import IngestService
from app.services.runtime import lineage_service

router = APIRouter()


def _service() -> IngestService:
    return IngestService(lineage_service=lineage_service)


@router.post("/", response_model=IngestResponseContract)
def create_ingest_job(payload: IngestRequestContract) -> IngestResponseContract:
    service = _service()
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
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (PolicyCheckFailedError, CanonicalPromotionBlockedError) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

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
        validation_outcome=envelope.canonical_record.metadata.get("validation_outcome", "pass"),
        lineage_references=lineage_refs,
    )
