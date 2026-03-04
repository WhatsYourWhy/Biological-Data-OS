from __future__ import annotations

from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class ObservabilitySnapshot:
    ingest_total: int
    ingest_durability_verified: int
    parser_failures: int
    canonical_rejections: int
    semantic_total: int
    ambiguity_rejections: int
    workflow_total: int
    workflow_retries: int
    workflow_timeouts: int
    agent_escalations: int

    @property
    def ingest_durability_rate(self) -> float:
        return (self.ingest_durability_verified / self.ingest_total) if self.ingest_total else 0.0

    @property
    def parser_failure_rate(self) -> float:
        return (self.parser_failures / self.ingest_total) if self.ingest_total else 0.0

    @property
    def canonical_rejection_rate(self) -> float:
        return (self.canonical_rejections / self.ingest_total) if self.ingest_total else 0.0

    @property
    def ambiguity_rate(self) -> float:
        return (self.ambiguity_rejections / self.semantic_total) if self.semantic_total else 0.0

    @property
    def workflow_retry_rate(self) -> float:
        return (self.workflow_retries / self.workflow_total) if self.workflow_total else 0.0

    @property
    def workflow_timeout_rate(self) -> float:
        return (self.workflow_timeouts / self.workflow_total) if self.workflow_total else 0.0

    @property
    def agent_escalation_rate(self) -> float:
        return (self.agent_escalations / self.workflow_total) if self.workflow_total else 0.0

    def as_dict(self) -> dict[str, float | int]:
        return {
            "ingest_total": self.ingest_total,
            "ingest_durability_verified": self.ingest_durability_verified,
            "ingest_durability_rate": self.ingest_durability_rate,
            "parser_failures": self.parser_failures,
            "parser_failure_rate": self.parser_failure_rate,
            "canonical_rejections": self.canonical_rejections,
            "canonical_rejection_rate": self.canonical_rejection_rate,
            "semantic_total": self.semantic_total,
            "ambiguity_rejections": self.ambiguity_rejections,
            "ambiguity_rate": self.ambiguity_rate,
            "workflow_total": self.workflow_total,
            "workflow_retries": self.workflow_retries,
            "workflow_retry_rate": self.workflow_retry_rate,
            "workflow_timeouts": self.workflow_timeouts,
            "workflow_timeout_rate": self.workflow_timeout_rate,
            "agent_escalations": self.agent_escalations,
            "agent_escalation_rate": self.agent_escalation_rate,
        }


class ObservabilityService:
    def __init__(self) -> None:
        self._lock = Lock()
        self._ingest_total = 0
        self._ingest_durability_verified = 0
        self._parser_failures = 0
        self._canonical_rejections = 0
        self._semantic_total = 0
        self._ambiguity_rejections = 0
        self._workflow_total = 0
        self._workflow_retries = 0
        self._workflow_timeouts = 0
        self._agent_escalations = 0

    def record_ingest_attempt(self) -> None:
        with self._lock:
            self._ingest_total += 1

    def record_ingest_durability(self, *, verified: bool) -> None:
        if not verified:
            return
        with self._lock:
            self._ingest_durability_verified += 1

    def record_parser_failure(self) -> None:
        with self._lock:
            self._parser_failures += 1

    def record_canonical_rejection(self) -> None:
        with self._lock:
            self._canonical_rejections += 1

    def record_semantic_result(self, *, rejected_reason: str | None) -> None:
        with self._lock:
            self._semantic_total += 1
            if rejected_reason and rejected_reason.startswith("ambiguous_mapping:"):
                self._ambiguity_rejections += 1

    def record_workflow_start(self) -> None:
        with self._lock:
            self._workflow_total += 1

    def record_workflow_retry(self) -> None:
        with self._lock:
            self._workflow_retries += 1

    def record_workflow_timeout(self) -> None:
        with self._lock:
            self._workflow_timeouts += 1

    def record_agent_escalation(self, *, escalated: bool) -> None:
        if not escalated:
            return
        with self._lock:
            self._agent_escalations += 1

    def snapshot(self) -> ObservabilitySnapshot:
        with self._lock:
            return ObservabilitySnapshot(
                ingest_total=self._ingest_total,
                ingest_durability_verified=self._ingest_durability_verified,
                parser_failures=self._parser_failures,
                canonical_rejections=self._canonical_rejections,
                semantic_total=self._semantic_total,
                ambiguity_rejections=self._ambiguity_rejections,
                workflow_total=self._workflow_total,
                workflow_retries=self._workflow_retries,
                workflow_timeouts=self._workflow_timeouts,
                agent_escalations=self._agent_escalations,
            )

    def metrics(self) -> dict[str, float | int]:
        return self.snapshot().as_dict()
