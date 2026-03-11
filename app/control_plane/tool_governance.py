from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from time import perf_counter
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ToolPolicyViolationError(RuntimeError):
    """Raised when a tool execution violates control-plane policy."""


class ToolSchemaValidationError(ValueError):
    """Raised when tool input/output payloads do not satisfy declared schemas."""


class RuntimeLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_duration_ms: int = Field(gt=0)
    max_retries: int = Field(ge=0, default=0)


class ToolDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    side_effects: tuple[str, ...] = Field(min_length=1)
    permissions: tuple[str, ...] = Field(min_length=1)
    execution_mode: Literal["deterministic", "probabilistic"]
    runtime_limits: RuntimeLimits
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    governed_pathways: tuple[str, ...] = Field(default_factory=tuple)

    @model_validator(mode="after")
    def validate_canonical_write_constraints(self) -> "ToolDefinition":
        is_canonical_write = any(effect == "canonical_write" for effect in self.side_effects)
        has_canonical_permission = any(permission == "canonical:write" for permission in self.permissions)
        if is_canonical_write and not has_canonical_permission:
            raise ValueError("canonical_write_requires_canonical:write_permission")
        if has_canonical_permission and not self.governed_pathways:
            raise ValueError("canonical:write_requires_governed_pathways")
        return self


class ToolExecutionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor: str = Field(min_length=1)
    payload: dict[str, Any]
    review_flags: tuple[str, ...] = Field(default_factory=tuple)
    governed_pathway: str | None = None


class ToolExecutionResult(BaseModel):
    output: dict[str, Any]
    output_reference: str


class ActionLedgerEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_id: str
    tool_name: str
    actor: str
    input_hash: str
    output_reference: str | None
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    review_flags: tuple[str, ...]


class AppendOnlyActionLedger:
    """Simple in-memory append-only action ledger."""

    def __init__(self) -> None:
        self._entries: list[ActionLedgerEntry] = []

    def append(self, entry: ActionLedgerEntry) -> None:
        self._entries.append(entry)

    def list_entries(self) -> tuple[ActionLedgerEntry, ...]:
        return tuple(self._entries)


@dataclass(frozen=True)
class _RegisteredTool:
    definition: ToolDefinition
    handler: Callable[[dict[str, Any]], dict[str, Any]]


class GovernedToolExecutor:
    def __init__(self, *, ledger: AppendOnlyActionLedger | None = None) -> None:
        self._ledger = ledger or AppendOnlyActionLedger()
        self._registry: dict[str, _RegisteredTool] = {}

    @property
    def ledger(self) -> AppendOnlyActionLedger:
        return self._ledger

    def register(self, definition: ToolDefinition, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self._registry[definition.name] = _RegisteredTool(definition=definition, handler=handler)

    def execute(self, *, tool_name: str, request: ToolExecutionRequest) -> ToolExecutionResult:
        if tool_name not in self._registry:
            raise KeyError(f"unknown_tool:{tool_name}")

        registered = self._registry[tool_name]
        definition = registered.definition
        self._validate_policy_guardrails(definition=definition, request=request)

        started_at = datetime.now(timezone.utc)
        started_perf = perf_counter()
        input_hash = _stable_hash(request.payload)
        output_reference: str | None = None

        try:
            _validate_payload_against_schema(payload=request.payload, schema=definition.input_schema, context="input")
            output = registered.handler(request.payload)
            _validate_payload_against_schema(payload=output, schema=definition.output_schema, context="output")
            output_reference = _stable_hash(output)
            return ToolExecutionResult(output=output, output_reference=output_reference)
        finally:
            completed_at = datetime.now(timezone.utc)
            duration_ms = int((perf_counter() - started_perf) * 1000)
            self._ledger.append(
                ActionLedgerEntry(
                    action_id=_stable_hash({"tool": tool_name, "at": started_at.isoformat(), "actor": request.actor}),
                    tool_name=tool_name,
                    actor=request.actor,
                    input_hash=input_hash,
                    output_reference=output_reference,
                    started_at=started_at,
                    completed_at=completed_at,
                    duration_ms=duration_ms,
                    review_flags=request.review_flags,
                )
            )

    @staticmethod
    def _validate_policy_guardrails(*, definition: ToolDefinition, request: ToolExecutionRequest) -> None:
        writes_canonical = any(effect == "canonical_write" for effect in definition.side_effects)
        if not writes_canonical:
            return
        if request.governed_pathway is None:
            raise ToolPolicyViolationError("direct_canonical_write_blocked")
        if request.governed_pathway not in definition.governed_pathways:
            raise ToolPolicyViolationError("canonical_write_requires_governed_pathway")
        review_triggered = any(flag.startswith("review_trigger:") for flag in request.review_flags)
        if review_triggered and request.governed_pathway != "review_governed_promotion":
            raise ToolPolicyViolationError("inferred_promotion_requires_review_governed_path")


def _stable_hash(value: Any) -> str:
    import json

    normalized = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(normalized.encode("utf-8")).hexdigest()


def _validate_payload_against_schema(*, payload: Any, schema: dict[str, Any], context: str) -> None:
    schema_type = schema.get("type")
    if schema_type != "object":
        raise ToolSchemaValidationError(f"{context}_schema_type_unsupported:{schema_type}")
    if not isinstance(payload, dict):
        raise ToolSchemaValidationError(f"{context}_payload_must_be_object")

    required = schema.get("required", [])
    for key in required:
        if key not in payload:
            raise ToolSchemaValidationError(f"{context}_missing_required:{key}")

    properties = schema.get("properties", {})
    additional_allowed = schema.get("additionalProperties", True)
    if not additional_allowed:
        unknown = set(payload.keys()).difference(properties.keys())
        if unknown:
            unknown_fields = ",".join(sorted(unknown))
            raise ToolSchemaValidationError(f"{context}_unknown_fields:{unknown_fields}")

    for key, expected in properties.items():
        if key not in payload:
            continue
        _validate_field_type(key=key, value=payload[key], expected_type=expected.get("type"), context=context)


def _validate_field_type(*, key: str, value: Any, expected_type: str | None, context: str) -> None:
    if expected_type is None:
        return

    type_map: dict[str, type[Any] | tuple[type[Any], ...]] = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "object": dict,
        "array": list,
    }
    python_type = type_map.get(expected_type)
    if python_type is None:
        raise ToolSchemaValidationError(f"{context}_unsupported_property_type:{expected_type}")
    if not isinstance(value, python_type):
        raise ToolSchemaValidationError(f"{context}_invalid_type:{key}:{expected_type}")
