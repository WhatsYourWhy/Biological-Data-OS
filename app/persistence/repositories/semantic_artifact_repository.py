from __future__ import annotations

from sqlalchemy.orm import Session

from app.persistence.models import (
    AliasTableModel,
    ConflictPolicyModel,
    CrosswalkTableModel,
    OntologySnapshotModel,
    ResolverVersionModel,
    SemanticArtifactVersionModel,
    SemanticArtifactDependencyModel,
    SemanticRecomputeJobModel,
    SemanticDiffArtifactModel,
)
from app.persistence.repositories._validation import require_non_empty


class SemanticArtifactRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_artifact_version(
        self,
        *,
        artifact_type: str,
        artifact_name: str,
        version: str,
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
    ) -> SemanticArtifactVersionModel:
        record = SemanticArtifactVersionModel(
            artifact_type=require_non_empty(artifact_type, field_name="artifact_type"),
            artifact_name=require_non_empty(artifact_name, field_name="artifact_name"),
            version=require_non_empty(version, field_name="version"),
            activation_status=require_non_empty(activation_status, field_name="activation_status"),
            compatibility_notes=compatibility_notes,
            artifact_metadata=metadata or {},
        )
        self.session.add(record)
        self.session.flush()
        return record

    def create_ontology_snapshot(
        self,
        *,
        artifact_version_id,
        term_mappings: dict[str, str],
        deprecated_ids: list[str] | None = None,
        snapshot_metadata: dict | None = None,
    ) -> OntologySnapshotModel:
        snapshot = OntologySnapshotModel(
            artifact_version_id=artifact_version_id,
            term_mappings=term_mappings,
            deprecated_ids=deprecated_ids or [],
            snapshot_metadata=snapshot_metadata or {},
        )
        self.session.add(snapshot)
        self.session.flush()
        return snapshot

    def create_alias_table(self, *, artifact_version_id, aliases: dict[str, str]) -> AliasTableModel:
        table = AliasTableModel(artifact_version_id=artifact_version_id, aliases=aliases)
        self.session.add(table)
        self.session.flush()
        return table

    def create_crosswalk_table(self, *, artifact_version_id, mappings: dict[str, str]) -> CrosswalkTableModel:
        table = CrosswalkTableModel(artifact_version_id=artifact_version_id, mappings=mappings)
        self.session.add(table)
        self.session.flush()
        return table

    def create_resolver_version(
        self,
        *,
        artifact_version_id,
        resolver_name: str,
        resolver_config: dict | None = None,
    ) -> ResolverVersionModel:
        version = ResolverVersionModel(
            artifact_version_id=artifact_version_id,
            resolver_name=require_non_empty(resolver_name, field_name="resolver_name"),
            resolver_config=resolver_config or {},
        )
        self.session.add(version)
        self.session.flush()
        return version

    def create_conflict_policy(self, *, artifact_version_id, policy_rules: dict) -> ConflictPolicyModel:
        policy = ConflictPolicyModel(artifact_version_id=artifact_version_id, policy_rules=policy_rules)
        self.session.add(policy)
        self.session.flush()
        return policy

    def get_ontology_snapshot(self, *, artifact_name: str, version: str) -> OntologySnapshotModel | None:
        return (
            self.session.query(OntologySnapshotModel)
            .join(SemanticArtifactVersionModel, OntologySnapshotModel.artifact_version_id == SemanticArtifactVersionModel.id)
            .filter(
                SemanticArtifactVersionModel.artifact_type == "ontology_snapshot",
                SemanticArtifactVersionModel.artifact_name == artifact_name,
                SemanticArtifactVersionModel.version == version,
            )
            .one_or_none()
        )

    def get_artifact_version(self, *, artifact_type: str, artifact_name: str, version: str) -> SemanticArtifactVersionModel | None:
        return (
            self.session.query(SemanticArtifactVersionModel)
            .filter(
                SemanticArtifactVersionModel.artifact_type == artifact_type,
                SemanticArtifactVersionModel.artifact_name == artifact_name,
                SemanticArtifactVersionModel.version == version,
            )
            .one_or_none()
        )

    def create_diff_artifact(self, *, base_artifact_version_id, target_artifact_version_id, report: dict) -> SemanticDiffArtifactModel:
        artifact = SemanticDiffArtifactModel(
            base_artifact_version_id=base_artifact_version_id,
            target_artifact_version_id=target_artifact_version_id,
            report=report,
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def create_dependency_mapping(
        self,
        *,
        artifact_version_id,
        object_kind: str,
        object_ref: str,
        object_version: str | None = None,
        owner_canonical_id: str | None = None,
        status: str = "fresh",
        metadata: dict | None = None,
        input_refs: list[dict] | None = None,
    ) -> SemanticArtifactDependencyModel:
        mapping = SemanticArtifactDependencyModel(
            artifact_version_id=artifact_version_id,
            object_kind=require_non_empty(object_kind, field_name="object_kind"),
            object_ref=require_non_empty(object_ref, field_name="object_ref"),
            object_version=object_version,
            owner_canonical_id=owner_canonical_id,
            status=require_non_empty(status, field_name="status"),
            input_refs=input_refs or [],
            dependency_metadata=metadata or {},
        )
        self.session.add(mapping)
        self.session.flush()
        return mapping

    def list_dependency_mappings(self, *, artifact_version_id) -> list[SemanticArtifactDependencyModel]:
        return (
            self.session.query(SemanticArtifactDependencyModel)
            .filter(SemanticArtifactDependencyModel.artifact_version_id == artifact_version_id)
            .order_by(
                SemanticArtifactDependencyModel.object_kind.asc(),
                SemanticArtifactDependencyModel.object_ref.asc(),
            )
            .all()
        )

    def list_dependency_mappings_for_upstream_change(self) -> list[SemanticArtifactDependencyModel]:
        return (
            self.session.query(SemanticArtifactDependencyModel)
            .order_by(
                SemanticArtifactDependencyModel.object_kind.asc(),
                SemanticArtifactDependencyModel.object_ref.asc(),
            )
            .all()
        )

    def update_dependency_status(self, *, dependency_id, status: str, stale_reason: str | None = None) -> SemanticArtifactDependencyModel | None:
        dependency = self.session.get(SemanticArtifactDependencyModel, dependency_id)
        if dependency is None:
            return None
        dependency.status = require_non_empty(status, field_name="status")
        dependency.stale_reason = stale_reason
        self.session.flush()
        return dependency

    def create_recompute_job(
        self,
        *,
        object_kind: str,
        object_ref: str,
        object_version: str | None,
        owner_canonical_id: str | None,
        job_type: str,
        priority: str,
        reason: str,
        audit_trail: list[dict] | None = None,
    ) -> SemanticRecomputeJobModel:
        job = SemanticRecomputeJobModel(
            object_kind=require_non_empty(object_kind, field_name="object_kind"),
            object_ref=require_non_empty(object_ref, field_name="object_ref"),
            object_version=object_version,
            owner_canonical_id=owner_canonical_id,
            job_type=require_non_empty(job_type, field_name="job_type"),
            priority=require_non_empty(priority, field_name="priority"),
            status="queued",
            reason=require_non_empty(reason, field_name="reason"),
            audit_trail=audit_trail or [],
        )
        self.session.add(job)
        self.session.flush()
        return job

    def dependency_staleness_by_object_kind(self) -> list[dict[str, object]]:
        rows = (
            self.session.query(
                SemanticArtifactDependencyModel.object_kind,
                SemanticArtifactDependencyModel.status,
                SemanticArtifactDependencyModel.id,
            )
            .all()
        )
        aggregates: dict[tuple[str, str], int] = {}
        for object_kind, status, _ in rows:
            key = (object_kind, status)
            aggregates[key] = aggregates.get(key, 0) + 1
        return [
            {
                "object_kind": object_kind,
                "status": status,
                "count": count,
            }
            for (object_kind, status), count in sorted(aggregates.items())
        ]

    def list_stale_dependencies_for_canonical(self, *, canonical_id: str) -> list[SemanticArtifactDependencyModel]:
        return (
            self.session.query(SemanticArtifactDependencyModel)
            .filter(
                SemanticArtifactDependencyModel.owner_canonical_id == canonical_id,
                SemanticArtifactDependencyModel.status == "stale",
                SemanticArtifactDependencyModel.object_kind == "derived_asset",
            )
            .order_by(SemanticArtifactDependencyModel.object_ref.asc())
            .all()
        )
