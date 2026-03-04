from __future__ import annotations

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends

from app.db import get_session
from app.persistence.models import CanonicalRecordModel
from app.services.contracts import CanonicalRecordSummaryContract, VersionSummaryContract

router = APIRouter()


@router.get("/")
def list_canonical_records(session: Session = Depends(get_session)) -> dict[str, list[CanonicalRecordSummaryContract]]:
    latest_per_canonical = (
        select(
            CanonicalRecordModel.canonical_id.label("canonical_id"),
            func.max(CanonicalRecordModel.record_version).label("max_version"),
        )
        .group_by(CanonicalRecordModel.canonical_id)
        .subquery()
    )
    rows = session.execute(
        select(CanonicalRecordModel)
        .join(
            latest_per_canonical,
            and_(
                CanonicalRecordModel.canonical_id == latest_per_canonical.c.canonical_id,
                CanonicalRecordModel.record_version == latest_per_canonical.c.max_version,
            ),
        )
        .order_by(CanonicalRecordModel.created_at.desc())
    ).scalars()

    records = [
        CanonicalRecordSummaryContract(
            canonical_id=row.canonical_id,
            record_id=str(row.id),
            version=VersionSummaryContract(current=row.record_version, latest_seen=row.record_version),
            validation_outcome=row.validation_outcome,
            validation_reasons=list(row.validation_stages or []),
            quality_summary=row.quality_flags,
            provenance_summary={
                "resolver_version": row.resolver_version,
                "rule_version": row.rule_version,
                "event_version": row.event_version,
            },
            lineage_links={
                "ingest_id": str(row.ingest_id),
                "workflow_run_id": row.evidence.get("workflow_run_id"),
                "transform_run_id": row.evidence.get("transform_run_id"),
            },
            version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
        )
        for row in rows
    ]
    return {"records": records}
