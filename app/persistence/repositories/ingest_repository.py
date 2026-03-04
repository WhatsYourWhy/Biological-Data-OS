from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.domain.enums import ValidationOutcome
from app.persistence.models import IngestModel
from app.persistence.repositories._validation import require_non_empty


class IngestRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_ingest(
        self,
        *,
        raw_artifact_id: uuid.UUID,
        ingestion_batch_id: str,
        schema_version: str,
        normalized_payload: dict,
        validation_outcome: ValidationOutcome = ValidationOutcome.PASS,
        validation_stages: list[dict] | None = None,
        event_version: int = 1,
    ) -> IngestModel:
        ingest = IngestModel(
            raw_artifact_id=raw_artifact_id,
            ingestion_batch_id=ingestion_batch_id,
            schema_version=require_non_empty(schema_version, field_name="schema_version"),
            normalized_payload=normalized_payload,
            validation_outcome=validation_outcome.value,
            validation_stages=validation_stages or [],
            event_version=event_version,
        )
        self.session.add(ingest)
        self.session.flush()
        return ingest

    def get_ingest(self, ingest_id: uuid.UUID) -> IngestModel | None:
        return self.session.get(IngestModel, ingest_id)
