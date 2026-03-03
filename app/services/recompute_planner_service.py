from __future__ import annotations

from dataclasses import dataclass

from app.persistence.models import SemanticArtifactDependencyModel
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository


@dataclass(frozen=True)
class RecomputeJob:
    job_type: str
    object_kind: str
    object_ref: str
    object_version: str | None
    reason: str


class RecomputePlannerService:
    def __init__(self, repository: SemanticArtifactRepository) -> None:
        self.repository = repository

    def plan_for_semantic_version_change(
        self,
        *,
        artifact_type: str,
        artifact_name: str,
        previous_version: str,
        new_version: str,
    ) -> dict:
        previous_artifact = self.repository.get_artifact_version(
            artifact_type=artifact_type,
            artifact_name=artifact_name,
            version=previous_version,
        )
        if previous_artifact is None:
            raise ValueError("previous_semantic_artifact_version_not_found")

        new_artifact = self.repository.get_artifact_version(
            artifact_type=artifact_type,
            artifact_name=artifact_name,
            version=new_version,
        )
        if new_artifact is None:
            raise ValueError("new_semantic_artifact_version_not_found")

        dependencies = self.repository.list_dependency_mappings(artifact_version_id=previous_artifact.id)
        stale_targets = [
            dependency
            for dependency in dependencies
            if dependency.object_kind in {"derived_asset", "model_training_snapshot"}
            and dependency.status != "stale"
        ]

        jobs = [
            self._to_job(
                dependency,
                reason=(
                    f"{artifact_type}:{artifact_name} advanced "
                    f"from {previous_version} to {new_version}"
                ),
            )
            for dependency in stale_targets
        ]

        for dependency in stale_targets:
            self.repository.update_dependency_status(
                dependency_id=dependency.id,
                status="stale",
                stale_reason=(
                    f"semantic_artifact_version_changed:{artifact_type}:{artifact_name}:{previous_version}->{new_version}"
                ),
            )

        return {
            "artifact": {
                "artifact_type": artifact_type,
                "artifact_name": artifact_name,
                "previous_version": previous_version,
                "new_version": new_version,
            },
            "affected_objects": [self._serialize_dependency(dep) for dep in dependencies],
            "recompute_jobs": [job.__dict__ for job in jobs],
        }

    def _to_job(self, dependency: SemanticArtifactDependencyModel, *, reason: str) -> RecomputeJob:
        job_type = "recompute_derived_asset" if dependency.object_kind == "derived_asset" else "retrain_model_snapshot"
        return RecomputeJob(
            job_type=job_type,
            object_kind=dependency.object_kind,
            object_ref=dependency.object_ref,
            object_version=dependency.object_version,
            reason=reason,
        )

    def _serialize_dependency(self, dependency: SemanticArtifactDependencyModel) -> dict:
        return {
            "object_kind": dependency.object_kind,
            "object_ref": dependency.object_ref,
            "object_version": dependency.object_version,
            "owner_canonical_id": dependency.owner_canonical_id,
            "status": dependency.status,
            "stale_reason": dependency.stale_reason,
        }
