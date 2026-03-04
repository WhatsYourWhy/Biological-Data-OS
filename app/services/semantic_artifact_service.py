from __future__ import annotations

from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository


class SemanticArtifactService:
    SUPPORTED_DEPENDENCY_OBJECT_KINDS = {
        "canonical_object",
        "derived_asset",
        "model_training_snapshot",
    }

    def __init__(self, repository: SemanticArtifactRepository) -> None:
        self.repository = repository

    def _create_artifact_version(
        self,
        *,
        artifact_type: str,
        artifact_name: str,
        version: str,
        activation_status: str,
        compatibility_notes: str | None,
        metadata: dict | None,
    ):
        return self.repository.create_artifact_version(
            artifact_type=artifact_type,
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )

    def register_ontology_snapshot(
        self,
        *,
        artifact_name: str,
        version: str,
        term_mappings: dict[str, str],
        deprecated_ids: list[str] | None = None,
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
        snapshot_metadata: dict | None = None,
    ) -> dict:
        artifact_version = self._create_artifact_version(
            artifact_type="ontology_snapshot",
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )
        snapshot = self.repository.create_ontology_snapshot(
            artifact_version_id=artifact_version.id,
            term_mappings=term_mappings,
            deprecated_ids=deprecated_ids,
            snapshot_metadata=snapshot_metadata,
        )
        return {"artifact_version": artifact_version, "snapshot": snapshot}

    def register_alias_table(
        self,
        *,
        artifact_name: str,
        version: str,
        aliases: dict[str, str],
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        artifact_version = self._create_artifact_version(
            artifact_type="alias_table",
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )
        table = self.repository.create_alias_table(artifact_version_id=artifact_version.id, aliases=aliases)
        return {"artifact_version": artifact_version, "alias_table": table}

    def register_crosswalk_table(
        self,
        *,
        artifact_name: str,
        version: str,
        mappings: dict[str, str],
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        artifact_version = self._create_artifact_version(
            artifact_type="crosswalk_table",
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )
        table = self.repository.create_crosswalk_table(artifact_version_id=artifact_version.id, mappings=mappings)
        return {"artifact_version": artifact_version, "crosswalk_table": table}

    def register_resolver_version(
        self,
        *,
        artifact_name: str,
        version: str,
        resolver_name: str,
        resolver_config: dict | None = None,
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        artifact_version = self._create_artifact_version(
            artifact_type="resolver_version",
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )
        resolver = self.repository.create_resolver_version(
            artifact_version_id=artifact_version.id,
            resolver_name=resolver_name,
            resolver_config=resolver_config,
        )
        return {"artifact_version": artifact_version, "resolver_version": resolver}

    def register_conflict_policy(
        self,
        *,
        artifact_name: str,
        version: str,
        policy_rules: dict,
        activation_status: str = "inactive",
        compatibility_notes: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        artifact_version = self._create_artifact_version(
            artifact_type="conflict_policy",
            artifact_name=artifact_name,
            version=version,
            activation_status=activation_status,
            compatibility_notes=compatibility_notes,
            metadata=metadata,
        )
        policy = self.repository.create_conflict_policy(artifact_version_id=artifact_version.id, policy_rules=policy_rules)
        return {"artifact_version": artifact_version, "conflict_policy": policy}

    def generate_ontology_diff(self, *, artifact_name: str, base_version: str, target_version: str) -> dict:
        base_snapshot = self.repository.get_ontology_snapshot(artifact_name=artifact_name, version=base_version)
        target_snapshot = self.repository.get_ontology_snapshot(artifact_name=artifact_name, version=target_version)
        if base_snapshot is None or target_snapshot is None:
            raise ValueError("ontology_snapshot_not_found")

        base_mappings = base_snapshot.term_mappings
        target_mappings = target_snapshot.term_mappings

        changed_mappings = [
            {
                "term": term,
                "from": base_mappings[term],
                "to": target_mappings[term],
            }
            for term in sorted(set(base_mappings).intersection(target_mappings))
            if base_mappings[term] != target_mappings[term] and bool(target_mappings[term])
        ]

        deprecated_ids = sorted(set(target_snapshot.deprecated_ids).difference(base_snapshot.deprecated_ids))

        newly_unresolved_terms = sorted(
            [
                term
                for term, mapped_id in base_mappings.items()
                if mapped_id and (term not in target_mappings or not target_mappings.get(term))
            ]
        )

        report = {
            "artifact_name": artifact_name,
            "base_version": base_version,
            "target_version": target_version,
            "changed_mappings": changed_mappings,
            "deprecated_ids": deprecated_ids,
            "newly_unresolved_terms": newly_unresolved_terms,
        }

        base_artifact = self.repository.get_artifact_version(
            artifact_type="ontology_snapshot", artifact_name=artifact_name, version=base_version
        )
        target_artifact = self.repository.get_artifact_version(
            artifact_type="ontology_snapshot", artifact_name=artifact_name, version=target_version
        )
        if base_artifact is None or target_artifact is None:
            raise ValueError("ontology_artifact_version_not_found")
        diff_artifact = self.repository.create_diff_artifact(
            base_artifact_version_id=base_artifact.id,
            target_artifact_version_id=target_artifact.id,
            report=report,
        )
        report["diff_artifact_id"] = str(diff_artifact.id)
        return report

    def map_dependency(
        self,
        *,
        artifact_type: str,
        artifact_name: str,
        version: str,
        object_kind: str,
        object_ref: str,
        object_version: str | None = None,
        owner_canonical_id: str | None = None,
        status: str = "fresh",
        metadata: dict | None = None,
        input_refs: list[dict] | None = None,
    ) -> dict:
        if object_kind not in self.SUPPORTED_DEPENDENCY_OBJECT_KINDS:
            raise ValueError("unsupported_dependency_object_kind")

        artifact_version = self.repository.get_artifact_version(
            artifact_type=artifact_type,
            artifact_name=artifact_name,
            version=version,
        )
        if artifact_version is None:
            raise ValueError("semantic_artifact_version_not_found")

        dependency = self.repository.create_dependency_mapping(
            artifact_version_id=artifact_version.id,
            object_kind=object_kind,
            object_ref=object_ref,
            object_version=object_version,
            owner_canonical_id=owner_canonical_id,
            status=status,
            metadata=metadata,
            input_refs=input_refs,
        )
        return {"artifact_version": artifact_version, "dependency": dependency}
