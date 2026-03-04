from __future__ import annotations

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends

from app.db import get_session
from app.persistence.models import SemanticAssertionModel
from app.services.contracts import SemanticAssertionSummaryContract

router = APIRouter()


@router.get("/")
def list_semantic_assertions(session: Session = Depends(get_session)) -> dict[str, list[SemanticAssertionSummaryContract]]:
    latest_per_assertion = (
        select(
            SemanticAssertionModel.assertion_id.label("assertion_id"),
            func.max(SemanticAssertionModel.assertion_version).label("max_version"),
        )
        .group_by(SemanticAssertionModel.assertion_id)
        .subquery()
    )
    rows = session.execute(
        select(SemanticAssertionModel)
        .join(
            latest_per_assertion,
            and_(
                SemanticAssertionModel.assertion_id == latest_per_assertion.c.assertion_id,
                SemanticAssertionModel.assertion_version == latest_per_assertion.c.max_version,
            ),
        )
        .order_by(SemanticAssertionModel.created_at.desc())
    ).scalars()

    assertions = [
        SemanticAssertionSummaryContract(
            assertion_id=row.assertion_id,
            assertion_version=row.assertion_version,
            canonical_record_id=str(row.canonical_record_id),
            state=row.state,
            validation_outcome=row.validation_outcome,
            validation_reasons=list(row.validation_stages or []),
            quality_summary={"validation_stages": row.validation_stages},
            provenance_summary={
                "resolver_version": row.resolver_version,
                "rule_version": row.rule_version,
                "ontology_version": row.ontology_version,
                "event_version": row.event_version,
            },
            lineage_links={
                "canonical_record_id": str(row.canonical_record_id),
                "workflow_run_id": row.evidence.get("workflow_run_id"),
            },
            version_metadata={"contract_version": "v1", "service_version": "1.0.0"},
        )
        for row in rows
    ]
    return {"assertions": assertions}
