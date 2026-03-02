from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable

from app.domain.canonical import CanonicalRecord
from app.domain.ingest import IngestRecord
from app.services.canonicalization_service import CanonicalizationService
from app.services.raw_store import RawStoreService


@dataclass(frozen=True)
class ReplayVerificationResult:
    matched: bool
    expected_hash: str
    replay_hash: str
    drift_reason: str | None = None


class ReplayVerificationService:
    def __init__(
        self,
        *,
        raw_store: RawStoreService,
        canonicalization_service: CanonicalizationService,
        parser: Callable[[bytes, str], dict[str, Any]],
    ) -> None:
        self.raw_store = raw_store
        self.canonicalization_service = canonicalization_service
        self.parser = parser

    def verify(
        self,
        *,
        canonical_record: CanonicalRecord,
        ingest_record: IngestRecord,
        media_type: str,
    ) -> ReplayVerificationResult:
        raw_artifact = self.raw_store.get_artifact(ingest_record.source_record_ref)
        replay_payload = self.raw_store.get_payload(raw_artifact)
        parsed = self.parser(replay_payload, media_type)
        replay_ingest = self.canonicalization_service.ingest_from_payload(
            parsed,
            source_record_ref=ingest_record.source_record_ref,
            batch_id=ingest_record.ingestion_batch_id,
            schema_version=ingest_record.schema_version,
        )
        replay_record = self.canonicalization_service.canonicalize(
            replay_ingest,
            canonical_id=canonical_record.canonical_id,
            workflow_run_id=canonical_record.workflow_run_id,
            input_artifact_hash=raw_artifact.content_hash,
        )

        expected_hash = self._payload_hash(canonical_record.canonical_payload)
        replay_hash = self._payload_hash(replay_record.canonical_payload)
        matched = expected_hash == replay_hash

        drift_reason = None
        if not matched:
            drift_reason = "canonical_payload_mismatch"

        return ReplayVerificationResult(
            matched=matched,
            expected_hash=expected_hash,
            replay_hash=replay_hash,
            drift_reason=drift_reason,
        )

    @staticmethod
    def _payload_hash(payload: dict[str, Any]) -> str:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()
