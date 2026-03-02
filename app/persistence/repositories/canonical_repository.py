from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.persistence.models import CanonicalRecordModel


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
        event_version: int = 1,
    ) -> CanonicalRecordModel:
        current_version = (
            self.session.query(func.max(CanonicalRecordModel.record_version))
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .scalar()
        )
        next_version = (current_version or 0) + 1

        record = CanonicalRecordModel(
            canonical_id=canonical_id,
            record_version=next_version,
            ingest_id=ingest_id,
            canonical_schema_version=canonical_schema_version,
            canonical_payload=canonical_payload,
            quality_flags=quality_flags or {},
            resolver_details=resolver_details or {},
            resolver_version=resolver_version,
            rule_version=rule_version,
            evidence={**(evidence or {}), "policy_outcomes": policy_outcomes or []},
            event_version=event_version,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get_current(self, canonical_id: str) -> CanonicalRecordModel | None:
        latest_version = (
            self.session.query(func.max(CanonicalRecordModel.record_version))
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .scalar()
        )
        if latest_version is None:
            return None
        return (
            self.session.query(CanonicalRecordModel)
            .filter(
                CanonicalRecordModel.canonical_id == canonical_id,
                CanonicalRecordModel.record_version == latest_version,
            )
            .one_or_none()
        )

    def list_versions(self, canonical_id: str) -> list[CanonicalRecordModel]:
        return (
            self.session.query(CanonicalRecordModel)
            .filter(CanonicalRecordModel.canonical_id == canonical_id)
            .order_by(CanonicalRecordModel.record_version.asc())
            .all()
        )
