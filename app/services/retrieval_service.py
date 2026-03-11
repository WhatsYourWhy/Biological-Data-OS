from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import perf_counter
from typing import Protocol

from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session, aliased

from app.persistence.models import (
    CanonicalRecordModel,
    IngestModel,
    LineageRecordModel,
    RawArtifactModel,
    SemanticArtifactDependencyModel,
    SemanticAssertionModel,
    WorkflowRunModel,
)
from app.services.schema_registry import validate_runtime_contract


@dataclass(frozen=True)
class RetrievalUseCase:
    name: str
    operational_value_rank: int
    justification: str


RETRIEVAL_USE_CASES: tuple[RetrievalUseCase, ...] = (
    RetrievalUseCase(
        name="record_lookup",
        operational_value_rank=1,
        justification="Fast canonical-id retrieval is the highest-frequency workflow for downstream services.",
    ),
    RetrievalUseCase(
        name="cohort_filtering",
        operational_value_rank=2,
        justification="Relational cohort filtering unlocks analytics/ops use without extra infra complexity.",
    ),
    RetrievalUseCase(
        name="lineage_traversal",
        operational_value_rank=3,
        justification="Lineage traversal is critical for auditability, but lower request volume than lookups.",
    ),
    RetrievalUseCase(
        name="semantic_search",
        operational_value_rank=4,
        justification="Vector search adds infrastructure overhead and should be introduced only for proven recall gaps.",
    ),
)


class VectorRetrievalBackend(Protocol):
    def semantic_search(self, *, query_text: str, limit: int) -> list[str]: ...


class GraphRetrievalBackend(Protocol):
    def traverse(self, *, canonical_id: str, depth: int) -> list[dict]: ...


@dataclass
class RetrievalQualityEvent:
    retrieval_type: str
    latency_ms: float
    hit_count: int
    hit_quality: float
    stale_index_detected: bool


@dataclass
class RetrievalResult:
    records: list[dict]
    quality_event: RetrievalQualityEvent


class RetrievalObservability:
    def __init__(self) -> None:
        self._events: list[RetrievalQualityEvent] = []

    def record(self, event: RetrievalQualityEvent) -> None:
        self._events.append(event)

    def list_events(self) -> list[RetrievalQualityEvent]:
        return list(self._events)


class RetrievalService:
    def __init__(
        self,
        session: Session,
        *,
        observability: RetrievalObservability | None = None,
        vector_backend: VectorRetrievalBackend | None = None,
        graph_backend: GraphRetrievalBackend | None = None,
        max_index_staleness: timedelta = timedelta(minutes=30),
    ) -> None:
        self.session = session
        self.observability = observability or RetrievalObservability()
        self.vector_backend = vector_backend
        self.graph_backend = graph_backend
        self.max_index_staleness = max_index_staleness

    def lookup_record(
        self,
        *,
        canonical_id: str,
        actor_role: str = "reader",
        evidence_required: bool = False,
    ) -> RetrievalResult:
        started = perf_counter()
        query = (
            select(CanonicalRecordModel)
            .where(CanonicalRecordModel.canonical_id == canonical_id)
            .order_by(CanonicalRecordModel.record_version.desc())
            .limit(1)
        )
        rows = self.session.execute(query).scalars().all()
        records = [
            self._serialize_canonical(
                row,
                actor_role=actor_role,
                assertion=self._latest_assertion_for_canonical(canonical_record_id=row.id),
            )
            for row in rows
        ]
        if evidence_required:
            records = [record for record in records if self._has_required_provenance(record)]
        return self._finalize("record_lookup", started, records)

    def filter_cohort(
        self,
        *,
        state: str | None = None,
        analyte: str | None = None,
        limit: int = 100,
        actor_role: str = "reader",
        evidence_required: bool = False,
    ) -> RetrievalResult:
        started = perf_counter()
        latest_canonical_versions = (
            select(
                CanonicalRecordModel.canonical_id.label("canonical_id"),
                func.max(CanonicalRecordModel.record_version).label("max_record_version"),
            )
            .group_by(CanonicalRecordModel.canonical_id)
            .subquery()
        )
        latest_assertion_versions = (
            select(
                SemanticAssertionModel.assertion_id.label("assertion_id"),
                func.max(SemanticAssertionModel.assertion_version).label("max_assertion_version"),
            )
            .group_by(SemanticAssertionModel.assertion_id)
            .subquery()
        )
        canonical_alias = aliased(CanonicalRecordModel)
        assertion_alias = aliased(SemanticAssertionModel)
        stmt: Select = (
            select(canonical_alias, assertion_alias)
            .join(
                latest_canonical_versions,
                and_(
                    canonical_alias.canonical_id == latest_canonical_versions.c.canonical_id,
                    canonical_alias.record_version == latest_canonical_versions.c.max_record_version,
                ),
            )
            .join(assertion_alias, assertion_alias.canonical_record_id == canonical_alias.id)
            .join(
                latest_assertion_versions,
                and_(
                    assertion_alias.assertion_id == latest_assertion_versions.c.assertion_id,
                    assertion_alias.assertion_version == latest_assertion_versions.c.max_assertion_version,
                ),
            )
            .order_by(canonical_alias.created_at.desc())
            .limit(limit)
        )
        predicates = []
        if state:
            predicates.append(assertion_alias.state == state)
        if analyte:
            predicates.append(func.lower(canonical_alias.canonical_payload["analyte"].as_string()) == analyte.lower())
        if predicates:
            stmt = stmt.where(and_(*predicates))

        rows = self.session.execute(stmt).all()
        records = [self._serialize_join(canonical=row[0], assertion=row[1], actor_role=actor_role) for row in rows]
        if evidence_required:
            records = [record for record in records if self._has_required_provenance(record)]
        return self._finalize("cohort_filtering", started, records)

    def traverse_lineage(self, *, workflow_run_id: str, event_prefix: str | None = None) -> RetrievalResult:
        started = perf_counter()
        latest_run_version = (
            select(func.max(WorkflowRunModel.run_version))
            .where(WorkflowRunModel.workflow_run_id == workflow_run_id)
            .scalar_subquery()
        )
        stmt: Select = (
            select(LineageRecordModel)
            .join(WorkflowRunModel, WorkflowRunModel.id == LineageRecordModel.workflow_run_id)
            .where(
                WorkflowRunModel.workflow_run_id == workflow_run_id,
                WorkflowRunModel.run_version == latest_run_version,
            )
            .order_by(LineageRecordModel.sequence_number.asc())
        )
        if event_prefix:
            stmt = stmt.where(LineageRecordModel.event_name.like(f"{event_prefix}%"))
        rows = self.session.execute(stmt).scalars().all()
        records = [
            {
                "event_name": row.event_name,
                "sequence_number": row.sequence_number,
                "operation_name": row.operation_name,
                "metadata": row.event_metadata,
            }
            for row in rows
        ]
        return self._finalize("lineage_traversal", started, records)

    def semantic_search(
        self,
        *,
        query_text: str,
        limit: int = 10,
        actor_role: str = "reader",
        evidence_required: bool = False,
    ) -> RetrievalResult:
        started = perf_counter()
        if self.vector_backend is None:
            records = [
                {
                    "status": "not_enabled",
                    "reason": "semantic_search_requires_vector_backend",
                    "query_text": query_text,
                }
            ]
            return self._finalize("semantic_search", started, records)

        canonical_ids = self.vector_backend.semantic_search(query_text=query_text, limit=limit)
        latest_canonical_versions = (
            select(
                CanonicalRecordModel.canonical_id.label("canonical_id"),
                func.max(CanonicalRecordModel.record_version).label("max_record_version"),
            )
            .where(CanonicalRecordModel.canonical_id.in_(canonical_ids))
            .group_by(CanonicalRecordModel.canonical_id)
            .subquery()
        )
        stmt = (
            select(CanonicalRecordModel)
            .join(
                latest_canonical_versions,
                and_(
                    CanonicalRecordModel.canonical_id == latest_canonical_versions.c.canonical_id,
                    CanonicalRecordModel.record_version == latest_canonical_versions.c.max_record_version,
                ),
            )
            .order_by(CanonicalRecordModel.created_at.desc())
        )
        rows = self.session.execute(stmt).scalars().all()
        records = [
            self._serialize_canonical(
                row,
                actor_role=actor_role,
                assertion=self._latest_assertion_for_canonical(canonical_record_id=row.id),
            )
            for row in rows
        ]
        if evidence_required:
            records = [record for record in records if self._has_required_provenance(record)]
        return self._finalize("semantic_search", started, records, candidate_count=max(1, len(canonical_ids)))

    def _serialize_canonical(
        self,
        row: CanonicalRecordModel,
        *,
        actor_role: str,
        assertion: SemanticAssertionModel | None,
    ) -> dict:
        policy_outcomes = row.evidence.get("policy_outcomes", [])
        warnings = self._stale_dependency_warnings(canonical_id=row.canonical_id)
        lineage_node_refs = self._lineage_node_refs(canonical=row, assertion=assertion)
        provenance = {
            "resolver_version": row.resolver_version,
            "rule_version": row.rule_version,
        }
        if self._is_denied(policy_outcomes=policy_outcomes, actor_role=actor_role):
            return {
                "canonical_id": row.canonical_id,
                "record_version": row.record_version,
                "access": "denied",
                "provenance": provenance,
                "policy_outcomes": policy_outcomes,
                "lineage_node_refs": lineage_node_refs,
                "warnings": warnings,
            }
        result = {
            "canonical_id": row.canonical_id,
            "record_version": row.record_version,
            "payload": row.canonical_payload,
            "provenance": provenance,
            "lineage_node_refs": lineage_node_refs,
            "policy_outcomes": policy_outcomes,
        }
        if warnings:
            result["warnings"] = warnings
        return result

    def _serialize_join(self, *, canonical: CanonicalRecordModel, assertion: SemanticAssertionModel, actor_role: str) -> dict:
        canonical_result = self._serialize_canonical(canonical, actor_role=actor_role, assertion=assertion)
        if canonical_result.get("access") == "denied":
            return canonical_result
        assertion_policy_outcomes = assertion.evidence.get("policy_outcomes", [])
        if self._is_denied(policy_outcomes=assertion_policy_outcomes, actor_role=actor_role):
            canonical_result["semantic"] = {
                "assertion_id": assertion.assertion_id,
                "assertion_version": assertion.assertion_version,
                "access": "denied",
                "policy_outcomes": assertion_policy_outcomes,
            }
            return canonical_result
        canonical_result["semantic"] = {
            "assertion_id": assertion.assertion_id,
            "assertion_version": assertion.assertion_version,
            "state": assertion.state,
            "asserted_value": assertion.asserted_value,
            "canonicalized_value": assertion.canonicalized_value,
            "inferred_value": assertion.inferred_value,
            "policy_outcomes": assertion_policy_outcomes,
        }
        return canonical_result


    def _latest_assertion_for_canonical(self, *, canonical_record_id) -> SemanticAssertionModel | None:
        return self.session.execute(
            select(SemanticAssertionModel)
            .where(SemanticAssertionModel.canonical_record_id == canonical_record_id)
            .order_by(SemanticAssertionModel.assertion_version.desc())
            .limit(1)
        ).scalar_one_or_none()

    def _lineage_node_refs(self, *, canonical: CanonicalRecordModel, assertion: SemanticAssertionModel | None) -> dict:
        ingest = self.session.get(IngestModel, canonical.ingest_id)
        raw_artifact = self.session.get(RawArtifactModel, ingest.raw_artifact_id) if ingest is not None else None

        return {
            "source_artifact": {
                "artifact_id": str(raw_artifact.id) if raw_artifact is not None else None,
                "content_hash": raw_artifact.content_hash if raw_artifact is not None else None,
                "event_version": raw_artifact.event_version if raw_artifact is not None else None,
            },
            "transform_run": {
                "run_id": canonical.evidence.get("transform_run_id"),
                "run_version": canonical.evidence.get("transform_run_version"),
            },
            "ontology_version": assertion.ontology_version if assertion is not None else None,
            "workflow_run": {
                "workflow_run_id": canonical.evidence.get("workflow_run_id"),
                "run_version": canonical.evidence.get("workflow_run_version"),
            },
        }

    def _has_required_provenance(self, record: dict) -> bool:
        lineage_refs = record.get("lineage_node_refs") or {}
        source_artifact = lineage_refs.get("source_artifact") or {}
        transform_run = lineage_refs.get("transform_run") or {}
        workflow_run = lineage_refs.get("workflow_run") or {}
        return all(
            [
                source_artifact.get("artifact_id"),
                source_artifact.get("event_version") is not None,
                source_artifact.get("content_hash"),
                transform_run.get("run_id"),
                transform_run.get("run_version") is not None,
                lineage_refs.get("ontology_version"),
                workflow_run.get("workflow_run_id"),
                workflow_run.get("run_version") is not None,
            ]
        )

    def _is_denied(self, *, policy_outcomes: list[dict], actor_role: str) -> bool:
        return any((not outcome.get("allowed", True)) and outcome.get("actor") == actor_role for outcome in policy_outcomes)

    def _stale_dependency_warnings(self, *, canonical_id: str) -> list[dict]:
        dependencies = self.session.execute(
            select(SemanticArtifactDependencyModel).where(
                SemanticArtifactDependencyModel.owner_canonical_id == canonical_id,
                SemanticArtifactDependencyModel.status == "stale",
                SemanticArtifactDependencyModel.object_kind == "derived_asset",
            )
        ).scalars().all()

        return [
            {
                "type": "stale_derived_asset",
                "object_ref": dependency.object_ref,
                "object_version": dependency.object_version,
                "reason": dependency.stale_reason,
            }
            for dependency in dependencies
        ]

    def _is_index_stale(self) -> bool:
        latest_update = self.session.execute(select(func.max(SemanticAssertionModel.updated_at))).scalar_one_or_none()
        if latest_update is None:
            return False
        latest_update_utc = latest_update.replace(tzinfo=UTC) if latest_update.tzinfo is None else latest_update.astimezone(UTC)
        return datetime.now(UTC) - latest_update_utc > self.max_index_staleness

    def _finalize(
        self,
        retrieval_type: str,
        started: float,
        records: list[dict],
        *,
        candidate_count: int | None = None,
    ) -> RetrievalResult:
        latency_ms = (perf_counter() - started) * 1000
        quality = (len(records) / max(1, candidate_count if candidate_count is not None else len(records))) if records else 0.0
        event = RetrievalQualityEvent(
            retrieval_type=retrieval_type,
            latency_ms=latency_ms,
            hit_count=len(records),
            hit_quality=quality,
            stale_index_detected=self._is_index_stale(),
        )
        validate_runtime_contract(
            "domain-payload-retrieval-result",
            {
                "records": records,
                "quality_event": {
                    "retrieval_type": event.retrieval_type,
                    "latency_ms": event.latency_ms,
                    "hit_count": event.hit_count,
                    "hit_quality": event.hit_quality,
                    "stale_index_detected": event.stale_index_detected,
                },
            },
        )
        self.observability.record(event)
        return RetrievalResult(records=records, quality_event=event)
