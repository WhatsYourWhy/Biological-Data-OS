from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from app.domain.canonical import CanonicalRecord
    from app.domain.ingest import IngestRecord
    from app.domain.review import ReviewTask
    from app.domain.semantic import SemanticAssertion
    from app.services.broker_service import BrokerEnvelope, BrokerQuery
    from app.services.raw_store import RawArtifact


class ArtifactRegistry(Protocol):
    def store_raw_bytes(
        self,
        payload: bytes,
        *,
        media_type: str,
        source_metadata: dict[str, Any] | None = None,
    ) -> RawArtifact: ...

    def get_payload(self, artifact: RawArtifact) -> bytes: ...


class CanonicalizationContract(Protocol):
    def ingest_from_payload(
        self,
        payload: dict[str, Any],
        *,
        source_record_ref: Any,
        batch_id: str,
        schema_version: str = "v1",
    ) -> IngestRecord: ...

    def canonicalize(
        self,
        ingest_record: IngestRecord,
        *,
        canonical_id: str,
        workflow_run_id: str,
        input_artifact_hash: str = "unknown",
    ) -> CanonicalRecord: ...


class SemanticResolutionContract(Protocol):
    def resolve(
        self,
        canonical_record: CanonicalRecord,
        *,
        source_metadata: dict[str, Any] | None = None,
    ) -> tuple[SemanticAssertion, ReviewTask | None]: ...


class LineageContract(Protocol):
    def append_event(self, event_name: str, **kwargs: Any) -> Any: ...

    def enforce_completeness(self, *, action: str) -> AbstractContextManager[None]: ...


class AuditEventService(Protocol):
    def append_event(self, event_name: str, **kwargs: Any) -> Any: ...


class WorkflowOrchestrator(Protocol):
    def run(self, payload: bytes, **kwargs: Any) -> Any: ...


class RetrievalBroker(Protocol):
    def query(self, request: BrokerQuery) -> BrokerEnvelope: ...
