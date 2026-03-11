from __future__ import annotations

import pytest

from app.control_plane.tool_governance import (
    AppendOnlyActionLedger,
    GovernedToolExecutor,
    ToolDefinition,
    ToolExecutionRequest,
    ToolPolicyViolationError,
    ToolSchemaValidationError,
)


def _definition(*, side_effects: tuple[str, ...] = ("read",), permissions: tuple[str, ...] = ("ingest:read",), governed_pathways: tuple[str, ...] = ()) -> ToolDefinition:
    return ToolDefinition(
        name="validate-sample",
        description="validate biological sample envelope",
        side_effects=side_effects,
        permissions=permissions,
        execution_mode="deterministic",
        runtime_limits={"max_duration_ms": 5000, "max_retries": 1},
        input_schema={
            "type": "object",
            "properties": {"sample_id": {"type": "string"}, "value": {"type": "number"}},
            "required": ["sample_id", "value"],
            "additionalProperties": False,
        },
        output_schema={
            "type": "object",
            "properties": {"status": {"type": "string"}, "score": {"type": "number"}},
            "required": ["status", "score"],
            "additionalProperties": False,
        },
        governed_pathways=governed_pathways,
    )


def test_tool_definition_requires_governed_pathway_for_canonical_writes() -> None:
    with pytest.raises(ValueError, match="canonical:write_requires_governed_pathways"):
        _definition(side_effects=("canonical_write",), permissions=("canonical:write",))


def test_executor_validates_input_and_output_schemas() -> None:
    executor = GovernedToolExecutor()
    definition = _definition()
    executor.register(definition, lambda _payload: {"status": "ok", "score": "high"})

    with pytest.raises(ToolSchemaValidationError, match="output_invalid_type:score:number"):
        executor.execute(
            tool_name=definition.name,
            request=ToolExecutionRequest(actor="qa-user", payload={"sample_id": "S-1", "value": 5.6}),
        )


def test_executor_records_append_only_ledger_entries_with_required_metadata() -> None:
    ledger = AppendOnlyActionLedger()
    executor = GovernedToolExecutor(ledger=ledger)
    definition = _definition()
    executor.register(definition, lambda payload: {"status": "ok", "score": payload["value"]})

    result = executor.execute(
        tool_name=definition.name,
        request=ToolExecutionRequest(actor="pipeline-service", payload={"sample_id": "S-2", "value": 12.3}, review_flags=("auto_review",)),
    )

    entries = ledger.list_entries()
    assert result.output_reference
    assert len(entries) == 1
    entry = entries[0]
    assert entry.actor == "pipeline-service"
    assert entry.input_hash
    assert entry.output_reference == result.output_reference
    assert entry.duration_ms >= 0
    assert entry.review_flags == ("auto_review",)


def test_executor_blocks_direct_canonical_writes_without_governed_pathway() -> None:
    definition = _definition(
        side_effects=("canonical_write",),
        permissions=("canonical:write",),
        governed_pathways=("canonicalization_pipeline",),
    )
    executor = GovernedToolExecutor()
    executor.register(definition, lambda payload: {"status": "ok", "score": payload["value"]})

    with pytest.raises(ToolPolicyViolationError, match="direct_canonical_write_blocked"):
        executor.execute(
            tool_name=definition.name,
            request=ToolExecutionRequest(actor="agent", payload={"sample_id": "S-9", "value": 1.1}),
        )

    allowed = executor.execute(
        tool_name=definition.name,
        request=ToolExecutionRequest(
            actor="agent",
            payload={"sample_id": "S-9", "value": 1.1},
            governed_pathway="canonicalization_pipeline",
        ),
    )
    assert allowed.output["status"] == "ok"


def test_prohibits_side_channel_truth_mutation_when_review_trigger_applies() -> None:
    definition = _definition(
        side_effects=("canonical_write",),
        permissions=("canonical:write",),
        governed_pathways=("canonicalization_pipeline", "review_governed_promotion"),
    )
    executor = GovernedToolExecutor()
    executor.register(definition, lambda payload: {"status": "ok", "score": payload["value"]})

    with pytest.raises(ToolPolicyViolationError, match="inferred_promotion_requires_review_governed_path"):
        executor.execute(
            tool_name=definition.name,
            request=ToolExecutionRequest(
                actor="agent",
                payload={"sample_id": "S-99", "value": 2.3},
                review_flags=("review_trigger:sensitive_join",),
                governed_pathway="canonicalization_pipeline",
            ),
        )


def test_allows_review_governed_path_for_triggered_inferred_promotion() -> None:
    definition = _definition(
        side_effects=("canonical_write",),
        permissions=("canonical:write",),
        governed_pathways=("canonicalization_pipeline", "review_governed_promotion"),
    )
    executor = GovernedToolExecutor()
    executor.register(definition, lambda payload: {"status": "ok", "score": payload["value"]})

    result = executor.execute(
        tool_name=definition.name,
        request=ToolExecutionRequest(
            actor="agent",
            payload={"sample_id": "S-99", "value": 2.3},
            review_flags=("review_trigger:sensitive_join",),
            governed_pathway="review_governed_promotion",
        ),
    )
    assert result.output["status"] == "ok"
