from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.enums import ValidationOutcome
from app.persistence.models import CanonicalRecordModel
from app.persistence.repositories._validation import require_non_empty


class CanonicalRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_version(
        self,
        *,
        canonical_id: str,
        ingest_id,
        canonical_schema_version: str,
        canonical_payload: dict,
        quality_flags: dict | None = None,
        resolver_details: dict | None = None,
        resolver_version: str,
        rule_version: str,
        evidence: dict | None = None,
        policy_outcomes: list[dict] | None = None,
        validation_outcome: ValidationOutcome = ValidationOutcome.PASS,
        validation_stages: list[dict] | None = None,
        event_version: int = 1,
    ) -> CanonicalRecordModel:
        latest_record = (
            self.session.query(CanonicalRecordModel.record_version)
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .order_by(CanonicalRecordModel.record_version.desc())
            .limit(1)
            .one_or_none()
        )
        next_version = ((latest_record[0] if latest_record else 0) + 1)

        record = CanonicalRecordModel(
            canonical_id=canonical_id,
            record_version=next_version,
            ingest_id=ingest_id,
            canonical_schema_version=require_non_empty(canonical_schema_version, field_name="canonical_schema_version"),
            canonical_payload=canonical_payload,
            quality_flags=quality_flags or {},
            resolver_details=resolver_details or {},
            resolver_version=require_non_empty(resolver_version, field_name="resolver_version"),
            rule_version=require_non_empty(rule_version, field_name="rule_version"),
            evidence={**(evidence or {}), "policy_outcomes": policy_outcomes or []},
            validation_outcome=validation_outcome.value,
            validation_stages=validation_stages or [],
            event_version=event_version,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get_current(self, canonical_id: str) -> CanonicalRecordModel | None:
        return (
            self.session.query(CanonicalRecordModel)
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .order_by(CanonicalRecordModel.record_version.desc())
            .limit(1)
            .one_or_none()
        )

    def list_versions(self, canonical_id: str) -> list[CanonicalRecordModel]:
        return (
            self.session.query(CanonicalRecordModel)
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .order_by(CanonicalRecordModel.record_version.asc())
            .all()
        )
