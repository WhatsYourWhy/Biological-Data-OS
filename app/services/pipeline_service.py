from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any

from app.domain.enums import SemanticState
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.services.errors import UnresolvedSemanticMappingError
from app.services.ingest_service import IngestEnvelope, IngestService
from app.services.lineage_service import LineageService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService


@dataclass(frozen=True)
class PipelineJob:
    payload: bytes
    media_type: str
    source_metadata: dict[str, Any]
    canonical_id: str
    workflow_run_id: str
    batch_id: str
    schema_version: str = "v1"


@dataclass(frozen=True)
class WorkflowResult:
    ingest_envelope: IngestEnvelope
    semantic_assertion: SemanticAssertion
    review_task: ReviewTask | None


class PipelineService:
    def __init__(
        self,
        *,
        ingest_service: IngestService | None = None,
        semantic_service: SemanticResolutionService | None = None,
        review_service: ReviewService | None = None,
        lineage_service: LineageService | None = None,
    ) -> None:
        self.lineage_service = lineage_service or LineageService()
        self.ingest_service = ingest_service or IngestService(lineage_service=self.lineage_service)
        self.semantic_service = semantic_service or SemanticResolutionService()
        self.review_service = review_service or ReviewService(lineage_service=self.lineage_service)

    def run(
        self,
        payload: bytes,
        *,
        media_type: str,
        source_metadata: dict[str, Any],
        canonical_id: str,
        workflow_run_id: str,
        batch_id: str,
        schema_version: str = "v1",
    ) -> WorkflowResult:
        envelope = self.ingest_service.ingest(
            payload,
            media_type=media_type,
            source_metadata=source_metadata,
            canonical_id=canonical_id,
            workflow_run_id=workflow_run_id,
            batch_id=batch_id,
            schema_version=schema_version,
        )

        ctx = self.lineage_service.enforce_completeness(action="pipeline.semantic_resolution") if self.lineage_service else nullcontext()
        with ctx:
            assertion, review_task = self.semantic_service.resolve(envelope.canonical_record)
            causation_id = f"wf:{workflow_run_id}:semantic"
            policy_outcome = (
                assertion.canonicalized_value.get("policy")
                if assertion.canonicalized_value
                else assertion.inferred_value.get("policy") if assertion.inferred_value else None
            )
            if policy_outcome is None:
                policy_outcome = {
                    "check_point": "semantic_resolution.confidence",
                    "allowed": not assertion.rejected_reason.startswith("policy_blocked:") if assertion.rejected_reason else True,
                    "reason_code": assertion.rejected_reason.split(":", 1)[1] if assertion.rejected_reason and assertion.rejected_reason.startswith("policy_blocked:") else "allowed",
                    "details": {"derived_from_state": assertion.state.value},
                }
            self.lineage_service.append_event(
                "policy.semantic_resolution.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": policy_outcome, "causation_id": causation_id},
            )
            self.lineage_service.append_event(
                "semantic_assertion.created",
                operation_name="semantic_resolution",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"state": assertion.state.value, "policy": policy_outcome, "causation_id": causation_id},
            )

            if assertion.state == SemanticState.REJECTED and review_task is not None:
                review_task = self.review_service.open_task(
                    semantic_assertion_ref=assertion.id,
                    reason=review_task.reason,
                    priority=review_task.priority,
                    workflow_run_id=workflow_run_id,
                )

            if assertion.state == SemanticState.BLOCKED:
                self.lineage_service.append_event(
                    "workflow_run.blocked",
                    operation_name="pipeline_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"reason": assertion.rejected_reason, "causation_id": causation_id},
                )
                raise UnresolvedSemanticMappingError(assertion.rejected_reason or "unresolved mapping")

            return WorkflowResult(
                ingest_envelope=envelope,
                semantic_assertion=assertion,
                review_task=review_task,
            )

    def run_batch(self, jobs: list[PipelineJob], *, max_workers: int = 4) -> list[WorkflowResult]:
        if not jobs:
            return []

        worker_count = max(1, min(max_workers, len(jobs)))

        def _execute(indexed_job: tuple[int, PipelineJob]) -> tuple[int, WorkflowResult]:
            index, job = indexed_job
            result = self.run(
                job.payload,
                media_type=job.media_type,
                source_metadata=job.source_metadata,
                canonical_id=job.canonical_id,
                workflow_run_id=job.workflow_run_id,
                batch_id=job.batch_id,
                schema_version=job.schema_version,
            )
            return index, result

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            indexed_results = list(executor.map(_execute, enumerate(jobs)))

        indexed_results.sort(key=lambda item: item[0])
        return [result for _, result in indexed_results]
