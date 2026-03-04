from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from app.domain.enums import SemanticState
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.services.errors import UnresolvedSemanticMappingError
from app.services.escalation_service import EscalationTriggerService
from app.services.ingest_service import IngestEnvelope, IngestService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService
from app.trust_plane import TrustPlaneGateway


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
        lineage_service=None,
        trust_plane: TrustPlaneGateway | None = None,
        escalation_service: EscalationTriggerService | None = None,
    ) -> None:
        self.trust_plane = trust_plane or TrustPlaneGateway(lineage_service=lineage_service)
        self.lineage_service = self.trust_plane.lineage_service
        self.ingest_service = ingest_service or IngestService(trust_plane=self.trust_plane)
        self.semantic_service = semantic_service or SemanticResolutionService(trust_plane=self.trust_plane)
        self.review_service = review_service or ReviewService(trust_plane=self.trust_plane)
        self.escalation_service = escalation_service or EscalationTriggerService()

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

        ctx = self.trust_plane.enforce_completeness(action="pipeline.semantic_resolution")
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
            self.trust_plane.append_event(
                "policy.semantic_resolution.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": policy_outcome, "causation_id": causation_id},
            )
            self.trust_plane.append_event(
                "semantic_assertion.created",
                operation_name="semantic_resolution",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"state": assertion.state.value, "policy": policy_outcome, "validation_outcome": (assertion.canonicalized_value or assertion.inferred_value or {}).get("validation_outcome", "quarantined" if assertion.state == SemanticState.BLOCKED else "review_required" if assertion.state == SemanticState.REJECTED else "pass"), "causation_id": causation_id},
            )

            escalation = self.escalation_service.assess(
                assertion=assertion,
                canonical_payload=envelope.canonical_record.canonical_payload,
                source_metadata=source_metadata,
            )
            self.review_service.track_workflow_escalation(escalated=escalation.escalated)
            self.trust_plane.append_event(
                "workflow_run.escalation_evaluated",
                operation_name="pipeline_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={
                    "escalated": escalation.escalated,
                    "reason_codes": escalation.reason_codes,
                    "candidate_evidence": escalation.candidate_evidence,
                    "causation_id": causation_id,
                },
            )

            should_open_escalation_review = escalation.escalated and review_task is None and assertion.state != SemanticState.BLOCKED
            if should_open_escalation_review:
                review_task = ReviewTask(
                    semantic_assertion_ref=assertion.id,
                    priority=escalation.priority,
                    reason=f"escalation_trigger:{','.join(escalation.reason_codes)}",
                )

            if review_task is not None and assertion.state != SemanticState.BLOCKED:
                review_task = self.review_service.open_task(
                    semantic_assertion_ref=assertion.id,
                    reason=review_task.reason,
                    priority=review_task.priority,
                    reason_codes=escalation.reason_codes,
                    candidate_evidence=escalation.candidate_evidence,
                    workflow_run_id=workflow_run_id,
                )

            if assertion.state == SemanticState.BLOCKED:
                self.trust_plane.append_event(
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
