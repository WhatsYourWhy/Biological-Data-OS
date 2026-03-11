from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from threading import Event, Lock
from time import perf_counter
from typing import Any

from app.domain.enums import ReviewClass, ReviewType, SemanticState
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.services.errors import IdempotencyConflictError, PolicyCheckFailedError, UnresolvedSemanticMappingError
from app.services.escalation_service import EscalationTriggerService
from app.services.ingest_service import IngestEnvelope, IngestService
from app.services.interfaces import LineageContract, SemanticResolutionContract
from app.services.observability_service import ObservabilityService
from app.services.review_service import ReviewService
from app.services.semantic_resolution_service import SemanticResolutionService
from app.trust_plane import PolicyContext, TrustPlaneGateway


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


def _derive_reason_codes(rejected_reason: str | None) -> list[str]:
    if not rejected_reason:
        return []
    if ":" in rejected_reason:
        return [rejected_reason.split(":", 1)[0]]
    return [rejected_reason]


class PipelineService:
    def __init__(
        self,
        *,
        ingest_service: IngestService | None = None,
        semantic_service: SemanticResolutionContract | None = None,
        review_service: ReviewService | None = None,
        lineage_service: LineageContract | None = None,
        trust_plane: TrustPlaneGateway | None = None,
        escalation_service: EscalationTriggerService | None = None,
        observability_service: ObservabilityService | None = None,
    ) -> None:
        self.trust_plane = trust_plane or TrustPlaneGateway(lineage_service=lineage_service)
        self.lineage_service = self.trust_plane.lineage_service
        self.observability_service = observability_service or ObservabilityService()
        self.ingest_service = ingest_service or IngestService(trust_plane=self.trust_plane, observability_service=self.observability_service)
        self.semantic_service = semantic_service or SemanticResolutionService(trust_plane=self.trust_plane)
        self.review_service = review_service or ReviewService(trust_plane=self.trust_plane, observability_service=self.observability_service)
        self.escalation_service = escalation_service or EscalationTriggerService()
        self._idempotency_lock = Lock()
        self._idempotent_results: dict[str, WorkflowResult] = {}
        self._idempotent_fingerprints: dict[str, str] = {}
        self._inflight_runs: dict[str, Event] = {}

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
        max_retries: int = 0,
        semantic_timeout_seconds: float | None = None,
    ) -> WorkflowResult:
        idempotency_key = str(source_metadata.get("workflow_idempotency_key") or source_metadata.get("idempotency_key") or workflow_run_id).strip()
        request_fingerprint = hashlib.sha256(
            payload + f"|{media_type}|{canonical_id}|{batch_id}|{schema_version}".encode("utf-8")
        ).hexdigest()
        cached = self._resolve_cached_workflow_result(
            idempotency_key=idempotency_key,
            fingerprint=request_fingerprint,
            workflow_run_id=workflow_run_id,
        )
        if cached is not None:
            return cached

        self.observability_service.record_workflow_start()
        try:
            workflow_policy = self.trust_plane.evaluate_workflow_mount(
                context=PolicyContext(
                    tenant_id=str(source_metadata.get("tenant_id", "default")),
                    data_policy_tier=str(source_metadata.get("data_policy_tier", "controlled")),
                    context_of_use="workflow_mount",
                    actor_id=str(source_metadata.get("actor", "workflow:system")),
                )
            )
            self.trust_plane.append_event(
                "policy.workflow_mount.evaluated",
                operation_name="policy_evaluator",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"decision": workflow_policy.to_dict()},
            )
            if not workflow_policy.allowed:
                raise PolicyCheckFailedError(workflow_policy.reason_code.value)

            envelope = self.ingest_service.ingest(
                payload,
                media_type=media_type,
                source_metadata=source_metadata,
                canonical_id=canonical_id,
                workflow_run_id=workflow_run_id,
                batch_id=batch_id,
                schema_version=schema_version,
            )

            attempt = 0
            while True:
                attempt += 1
                try:
                    result = self._run_semantic_phase(
                        envelope=envelope,
                        source_metadata=source_metadata,
                        workflow_run_id=workflow_run_id,
                        semantic_timeout_seconds=semantic_timeout_seconds,
                        semantic_attempt=attempt,
                    )
                    self._release_inflight_workflow(idempotency_key=idempotency_key, cache_result=result)
                    return result
                except TimeoutError:
                    self.observability_service.record_workflow_timeout()
                    self.trust_plane.append_event(
                        "workflow_run.timeout",
                        operation_name="pipeline_service",
                        operation_version="1.0.0",
                        workflow_run_id=workflow_run_id,
                        metadata={"attempt": attempt, "max_retries": max_retries},
                    )
                    if attempt > max_retries:
                        raise
                    self.observability_service.record_workflow_retry()
                    self.trust_plane.append_event(
                        "workflow_run.retry_scheduled",
                        operation_name="pipeline_service",
                        operation_version="1.0.0",
                        workflow_run_id=workflow_run_id,
                        metadata={"attempt": attempt + 1, "reason": "semantic_timeout"},
                    )
        except Exception:
            self._release_inflight_workflow(idempotency_key=idempotency_key, cache_result=None)
            raise

    def _resolve_cached_workflow_result(self, *, idempotency_key: str, fingerprint: str, workflow_run_id: str) -> WorkflowResult | None:
        should_wait = False
        waiter: Event | None = None
        with self._idempotency_lock:
            existing_fingerprint = self._idempotent_fingerprints.get(idempotency_key)
            if existing_fingerprint is not None and existing_fingerprint != fingerprint:
                raise IdempotencyConflictError("idempotency_key_reused_with_different_workflow_payload")
            cached = self._idempotent_results.get(idempotency_key)
            if cached is not None:
                self.trust_plane.append_event(
                    "pipeline.duplicate_detected",
                    operation_name="pipeline_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"idempotency_key": idempotency_key, "semantic_assertion_id": str(cached.semantic_assertion.id)},
                )
                return cached
            waiter = self._inflight_runs.get(idempotency_key)
            if waiter is None:
                waiter = Event()
                self._inflight_runs[idempotency_key] = waiter
                self._idempotent_fingerprints[idempotency_key] = fingerprint
                return None
            should_wait = True

        if should_wait and waiter is not None:
            waiter.wait()
            with self._idempotency_lock:
                cached = self._idempotent_results.get(idempotency_key)
                if cached is not None:
                    return cached
            raise IdempotencyConflictError("idempotency_wait_completed_without_cached_workflow")
        return None

    def _release_inflight_workflow(self, *, idempotency_key: str, cache_result: WorkflowResult | None) -> None:
        with self._idempotency_lock:
            waiter = self._inflight_runs.pop(idempotency_key, None)
            if cache_result is None:
                self._idempotent_fingerprints.pop(idempotency_key, None)
            else:
                self._idempotent_results[idempotency_key] = cache_result
            if waiter is not None:
                waiter.set()

    def _resolve_semantic(self, canonical_record, source_metadata: dict[str, Any]) -> tuple[SemanticAssertion, ReviewTask | None]:
        return self.semantic_service.resolve(canonical_record, source_metadata=source_metadata)

    def _run_semantic_phase(
        self,
        *,
        envelope: IngestEnvelope,
        source_metadata: dict[str, Any],
        workflow_run_id: str,
        semantic_timeout_seconds: float | None,
        semantic_attempt: int,
    ) -> WorkflowResult:
        ctx = self.trust_plane.enforce_completeness(action="pipeline.semantic_resolution")
        with ctx:
            started = perf_counter()
            if semantic_timeout_seconds is None:
                assertion, review_task = self._resolve_semantic(envelope.canonical_record, source_metadata)
            else:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(self._resolve_semantic, envelope.canonical_record, source_metadata)
                    try:
                        assertion, review_task = future.result(timeout=semantic_timeout_seconds)
                    except FutureTimeoutError as exc:
                        future.cancel()
                        raise TimeoutError("semantic_resolution_timeout") from exc

            causation_id = f"wf:{workflow_run_id}:semantic:{semantic_attempt}"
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
                metadata={"decision": policy_outcome, "causation_id": causation_id, "attempt": semantic_attempt},
            )
            self.trust_plane.append_event(
                "semantic_assertion.created",
                operation_name="semantic_resolution",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={
                    "state": assertion.state.value,
                    "policy": policy_outcome,
                    "validation_outcome": (assertion.canonicalized_value or assertion.inferred_value or {}).get(
                        "validation_outcome",
                        "quarantined" if assertion.state == SemanticState.BLOCKED else "review_required" if assertion.state == SemanticState.REJECTED else "pass",
                    ),
                    "reason_codes": _derive_reason_codes(assertion.rejected_reason),
                    "causation_id": causation_id,
                    "attempt": semantic_attempt,
                },
            )
            self.observability_service.record_semantic_result(rejected_reason=assertion.rejected_reason)
            self.trust_plane.append_event(
                "semantic_assertion.observability_traced",
                operation_name="pipeline_service",
                operation_version="1.0.0",
                workflow_run_id=workflow_run_id,
                metadata={"latency_ms": round((perf_counter() - started) * 1000, 2), "state": assertion.state.value, "causation_id": causation_id, "attempt": semantic_attempt},
            )

            escalation = self.escalation_service.assess(
                assertion=assertion,
                canonical_payload=envelope.canonical_record.canonical_payload,
                source_metadata=source_metadata,
            )
            self.review_service.track_workflow_escalation(escalated=escalation.escalated)
            self.observability_service.record_agent_escalation(escalated=escalation.escalated)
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
                    "attempt": semantic_attempt,
                },
            )
            if escalation.escalated:
                self.trust_plane.append_event(
                    "workflow_run.agent_escalated",
                    operation_name="pipeline_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={"reason_codes": escalation.reason_codes, "causation_id": causation_id, "attempt": semantic_attempt},
                )

            should_open_escalation_review = escalation.escalated and review_task is None and assertion.state != SemanticState.BLOCKED
            if should_open_escalation_review:
                review_task = ReviewTask(
                    semantic_assertion_ref=assertion.id,
                    priority=escalation.priority,
                    reason=f"escalation_trigger:{','.join(escalation.reason_codes)}",
                )

            if review_task is not None and assertion.state != SemanticState.BLOCKED:
                review_type = ReviewType.INFERRED_PROMOTION if assertion.state == SemanticState.INFERRED else ReviewType.ESCALATION
                if assertion.state == SemanticState.REJECTED:
                    review_type = ReviewType.SEMANTIC_MAPPING
                review_task = self.review_service.open_task(
                    semantic_assertion_ref=assertion.id,
                    reason=review_task.reason,
                    priority=review_task.priority,
                    review_class=ReviewClass.GOVERNANCE,
                    review_type=review_type,
                    subject_ref=envelope.canonical_record.canonical_id,
                    reason_codes=escalation.reason_codes,
                    evidence_refs=[f"wf:{workflow_run_id}:semantic:{assertion.id}"],
                    candidate_evidence=escalation.candidate_evidence,
                    assignee="reviewer:queue",
                    workflow_run_id=workflow_run_id,
                )

            if assertion.state == SemanticState.BLOCKED:
                self.trust_plane.append_event(
                    "workflow_run.blocked",
                    operation_name="pipeline_service",
                    operation_version="1.0.0",
                    workflow_run_id=workflow_run_id,
                    metadata={
                        "reason": assertion.rejected_reason,
                        "reason_codes": _derive_reason_codes(assertion.rejected_reason),
                        "causation_id": causation_id,
                        "attempt": semantic_attempt,
                    },
                )
                raise UnresolvedSemanticMappingError(assertion.rejected_reason or "unresolved mapping")

            return WorkflowResult(
                ingest_envelope=envelope,
                semantic_assertion=assertion,
                review_task=review_task,
            )

    def observability_metrics(self) -> dict[str, float | int]:
        return self.observability_service.metrics()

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
