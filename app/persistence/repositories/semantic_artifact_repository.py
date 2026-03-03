from __future__ import annotations

from sqlalchemy.orm import Session

from app.persistence.models import (
    AliasTableModel,
    ConflictPolicyModel,
    CrosswalkTableModel,
    OntologySnapshotModel,
    ResolverVersionModel,
    SemanticArtifactVersionModel,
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
