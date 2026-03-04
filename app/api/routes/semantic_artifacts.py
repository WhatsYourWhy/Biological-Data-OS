from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.services.recompute_planner_service import RecomputePlannerService
from app.services.semantic_artifact_service import SemanticArtifactService

router = APIRouter()


class ArtifactVersionPayload(BaseModel):
    artifact_name: str
    version: str
    activation_status: str = "inactive"
    compatibility_notes: str | None = None
    metadata: dict = Field(default_factory=dict)


class OntologySnapshotPayload(ArtifactVersionPayload):
    term_mappings: dict[str, str]
    deprecated_ids: list[str] = Field(default_factory=list)
    snapshot_metadata: dict = Field(default_factory=dict)


class AliasTablePayload(ArtifactVersionPayload):
    aliases: dict[str, str]


class CrosswalkTablePayload(ArtifactVersionPayload):
    mappings: dict[str, str]


class ResolverVersionPayload(ArtifactVersionPayload):
    resolver_name: str
    resolver_config: dict = Field(default_factory=dict)


class ConflictPolicyPayload(ArtifactVersionPayload):
    policy_rules: dict


class DiffRequestPayload(BaseModel):
    artifact_name: str
    base_version: str
    target_version: str


class DependencyMappingPayload(BaseModel):
    artifact_type: str
    artifact_name: str
    version: str
    object_kind: str
    object_ref: str
    object_version: str | None = None
    owner_canonical_id: str | None = None
    status: str = "fresh"
    input_refs: list[dict] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class RecomputePlanPayload(BaseModel):
    artifact_type: str
    artifact_name: str
    previous_version: str
    new_version: str


class UpstreamVersionChangePayload(BaseModel):
    change_domain: str
    previous_version: str
    new_version: str


def _service(session: Session) -> SemanticArtifactService:
    return SemanticArtifactService(SemanticArtifactRepository(session))


@router.post("/ontology-snapshots")
def create_ontology_snapshot(payload: OntologySnapshotPayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.register_ontology_snapshot(**payload.model_dump())
    session.commit()
    return {
        "artifact_version_id": str(result["artifact_version"].id),
        "snapshot_id": str(result["snapshot"].id),
    }


@router.post("/alias-tables")
def create_alias_table(payload: AliasTablePayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.register_alias_table(**payload.model_dump())
    session.commit()
    return {"artifact_version_id": str(result["artifact_version"].id), "alias_table_id": str(result["alias_table"].id)}


@router.post("/crosswalk-tables")
def create_crosswalk_table(payload: CrosswalkTablePayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.register_crosswalk_table(**payload.model_dump())
    session.commit()
    return {
        "artifact_version_id": str(result["artifact_version"].id),
        "crosswalk_table_id": str(result["crosswalk_table"].id),
    }


@router.post("/resolver-versions")
def create_resolver_version(payload: ResolverVersionPayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.register_resolver_version(**payload.model_dump())
    session.commit()
    return {
        "artifact_version_id": str(result["artifact_version"].id),
        "resolver_version_id": str(result["resolver_version"].id),
    }


@router.post("/conflict-policies")
def create_conflict_policy(payload: ConflictPolicyPayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.register_conflict_policy(**payload.model_dump())
    session.commit()
    return {
        "artifact_version_id": str(result["artifact_version"].id),
        "conflict_policy_id": str(result["conflict_policy"].id),
    }


@router.post("/diff-report")
def create_diff_report(payload: DiffRequestPayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    report = service.generate_ontology_diff(**payload.model_dump())
    session.commit()
    return report


@router.post("/dependency-mappings")
def create_dependency_mapping(payload: DependencyMappingPayload, session: Session = Depends(get_session)) -> dict:
    service = _service(session)
    result = service.map_dependency(**payload.model_dump())
    session.commit()
    return {
        "artifact_version_id": str(result["artifact_version"].id),
        "dependency_id": str(result["dependency"].id),
    }


@router.post("/recompute-plan")
def create_recompute_plan(payload: RecomputePlanPayload, session: Session = Depends(get_session)) -> dict:
    planner = RecomputePlannerService(SemanticArtifactRepository(session))
    plan = planner.plan_for_semantic_version_change(**payload.model_dump())
    session.commit()
    return plan


@router.post("/upstream-version-recompute-plan")
def create_upstream_recompute_plan(payload: UpstreamVersionChangePayload, session: Session = Depends(get_session)) -> dict:
    planner = RecomputePlannerService(SemanticArtifactRepository(session))
    plan = planner.plan_for_upstream_version_change(**payload.model_dump())
    session.commit()
    return plan
