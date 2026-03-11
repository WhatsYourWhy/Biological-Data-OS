from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.common import RecordReference
from app.domain.enums import SemanticState

REPO_ROOT = Path(__file__).resolve().parents[2]


class IngestEnvelopeSchemaModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "schema_path": "schemas/payloads/domain/ingest/envelope_v1.json",
            "schema_version": "v1",
            "contract_family": "domain-payload-ingest-envelope",
        },
    )

    media_type: str
    source_metadata: dict[str, Any]
    schema_version: str
    payload: dict[str, Any]


class CanonicalEnvelopeSchemaModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "schema_path": "schemas/envelopes/canonical/v1.json",
            "schema_version": "v1",
            "contract_family": "canonical-envelope",
        },
    )

    canonical_id: str
    ingest_record_ref: str
    canonical_payload: dict[str, Any]


class SemanticPayloadSchemaModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "schema_path": "schemas/payloads/domain/semantic/assertion_v1.json",
            "schema_version": "v1",
            "contract_family": "domain-payload-semantic-assertion",
        },
    )

    canonical_record_ref: str
    state: SemanticState
    asserted_value: dict[str, Any]
    canonicalized_value: dict[str, Any] | None = None
    inferred_value: dict[str, Any] | None = None
    rejected_reason: str | None = None


class EventActorSchemaModel(BaseModel):
    actor_id: str
    actor_type: str


class BaseEventEnvelopeSchemaModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "schema_path": "schemas/envelopes/events/base_v1.json",
            "schema_version": "v1",
            "contract_family": "base-event-envelope",
        },
    )

    event_id: str
    event_type: str
    schema_version: str
    tenant_id: str
    correlation_id: str
    causation_id: str
    actor: EventActorSchemaModel
    occurred_at: str
    recorded_at: str
    payload: dict[str, Any]


class RetrievalResultSchemaModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "schema_path": "schemas/payloads/domain/retrieval/result_v1.json",
            "schema_version": "v1",
            "contract_family": "domain-payload-retrieval-result",
        },
    )

    records: list[dict[str, Any]]
    quality_event: dict[str, Any]


RUNTIME_SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "domain-payload-ingest-envelope": IngestEnvelopeSchemaModel,
    "canonical-envelope": CanonicalEnvelopeSchemaModel,
    "domain-payload-semantic-assertion": SemanticPayloadSchemaModel,
    "base-event-envelope": BaseEventEnvelopeSchemaModel,
    "domain-payload-retrieval-result": RetrievalResultSchemaModel,
}


def validate_runtime_contract(contract_family: str, payload: dict[str, Any]) -> None:
    model = RUNTIME_SCHEMA_MODELS[contract_family]
    model.model_validate(payload)


def load_authoritative_schema(contract_family: str) -> dict[str, Any]:
    model = RUNTIME_SCHEMA_MODELS[contract_family]
    meta = model.model_config.get("json_schema_extra", {})
    schema_path = meta.get("schema_path")
    if not isinstance(schema_path, str):
        raise ValueError(f"missing_schema_path:{contract_family}")
    with (REPO_ROOT / schema_path).open("r", encoding="utf-8") as fh:
        return json.load(fh)
