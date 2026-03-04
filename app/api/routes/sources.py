from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.persistence.repositories.source_repository import SourceRepository
from app.policy import PolicyEvaluator
from app.services.errors import ERROR_CODE_POLICY_DENIAL
from app.services.contracts import ErrorContract, SourcePayloadContract, SourceSummaryContract

router = APIRouter()


def _repo(session: Session) -> SourceRepository:
    return SourceRepository(session)


@router.get("/")
def list_sources(session: Session = Depends(get_session)) -> dict[str, list[SourceSummaryContract]]:
    rows = _repo(session).list_source_systems()
    return {
        "sources": [
            SourceSummaryContract(
                id=str(row.id),
                name=row.name,
                description=row.description,
                metadata=row.system_metadata,
                created_at=row.created_at.isoformat(),
                updated_at=row.updated_at.isoformat(),
            )
            for row in rows
        ]
    }


@router.post("/", response_model=SourceSummaryContract)
def create_source(
    payload: SourcePayloadContract,
    session: Session = Depends(get_session),
    actor: str = Query(default="source-admin"),
) -> SourceSummaryContract:
    decision = PolicyEvaluator().evaluate_ingest_access(source_metadata={**payload.metadata, "source": payload.name, "actor": actor})
    if not decision.allowed:
        raise HTTPException(
            status_code=403,
            detail=ErrorContract(
                code=ERROR_CODE_POLICY_DENIAL,
                message="source mutation denied by policy",
                reason_code=decision.reason_code.value,
                details={"route": "/sources/", "actor": actor},
            ).model_dump(mode="json"),
        )

    repo = _repo(session)
    try:
        row = repo.create_source_system(name=payload.name, description=payload.description, metadata=payload.metadata)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="source_name_already_exists") from exc

    return SourceSummaryContract(
        id=str(row.id),
        name=row.name,
        description=row.description,
        metadata=row.system_metadata,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


@router.get("/{source_id}", response_model=SourceSummaryContract)
def get_source(source_id: UUID, session: Session = Depends(get_session)) -> SourceSummaryContract:
    row = _repo(session).get_source_system(source_id)
    if row is None:
        raise HTTPException(status_code=404, detail="source_not_found")
    return SourceSummaryContract(
        id=str(row.id),
        name=row.name,
        description=row.description,
        metadata=row.system_metadata,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


@router.patch("/{source_id}", response_model=SourceSummaryContract)
def update_source(
    source_id: UUID,
    payload: SourcePayloadContract,
    session: Session = Depends(get_session),
    actor: str = Query(default="source-admin"),
) -> SourceSummaryContract:
    decision = PolicyEvaluator().evaluate_ingest_access(source_metadata={**payload.metadata, "source": payload.name, "actor": actor})
    if not decision.allowed:
        raise HTTPException(
            status_code=403,
            detail=ErrorContract(
                code=ERROR_CODE_POLICY_DENIAL,
                message="source mutation denied by policy",
                reason_code=decision.reason_code.value,
                details={"route": f"/sources/{source_id}", "actor": actor},
            ).model_dump(mode="json"),
        )

    repo = _repo(session)
    try:
        row = repo.update_source_system(
            source_id,
            name=payload.name,
            description=payload.description,
            metadata=payload.metadata,
        )
        if row is None:
            session.rollback()
            raise HTTPException(status_code=404, detail="source_not_found")
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="source_name_already_exists") from exc

    return SourceSummaryContract(
        id=str(row.id),
        name=row.name,
        description=row.description,
        metadata=row.system_metadata,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


@router.delete("/{source_id}")
def delete_source(source_id: UUID, session: Session = Depends(get_session), actor: str = Query(default="source-admin")) -> dict[str, object]:
    decision = PolicyEvaluator().evaluate_ingest_access(source_metadata={"source": str(source_id), "actor": actor})
    if not decision.allowed:
        raise HTTPException(
            status_code=403,
            detail=ErrorContract(
                code=ERROR_CODE_POLICY_DENIAL,
                message="source deletion denied by policy",
                reason_code=decision.reason_code.value,
                details={"route": f"/sources/{source_id}", "actor": actor},
            ).model_dump(mode="json"),
        )

    deleted = _repo(session).delete_source_system(source_id)
    if not deleted:
        session.rollback()
        raise HTTPException(status_code=404, detail="source_not_found")
    session.commit()
    return {"deleted": True, "source_id": str(source_id)}
