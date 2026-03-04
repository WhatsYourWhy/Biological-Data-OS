from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.services.canonicalization_service import CanonicalizationService
from app.services.errors import ParserFailureError, UnresolvedSemanticMappingError
from app.services.pipeline_service import PipelineService
from app.services.semantic_resolution_service import SemanticResolutionService

FIXTURE_FILES = [
    Path("tests/fixtures/gold/parser_semantic_lineage.json"),
    Path("tests/fixtures/silver/parser_semantic_lineage.json"),
]


def _load_suite(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _rule_signature(rules: list[Any]) -> list[dict[str, str]]:
    return [{"name": rule.name, "version": rule.version} for rule in rules]


@pytest.mark.parametrize("fixture_file", FIXTURE_FILES)
def test_fixture_version_lock_matches_current_rule_and_resolver_versions(fixture_file: Path) -> None:
    suite = _load_suite(fixture_file)
    canonical_service = CanonicalizationService()
    semantic_service = SemanticResolutionService()

    assert suite["version_lock"]["canonical_rules"] == _rule_signature(canonical_service.rule_engine.rules)
    assert suite["version_lock"]["semantic_rules"] == _rule_signature(semantic_service.rule_engine.rules)


@pytest.mark.parametrize(
    "fixture_file,case",
    [
        (fixture_file, case)
        for fixture_file in FIXTURE_FILES
        for case in _load_suite(fixture_file)["cases"]
    ],
)
def test_evaluation_dataset_cases_cover_parser_canonical_semantic_and_lineage(
    fixture_file: Path,
    case: dict[str, Any],
) -> None:
    pipeline = PipelineService()
    expected = case["expected"]
    payload_bytes = (
        case["input"]["raw_payload"].encode("utf-8")
        if "raw_payload" in case["input"]
        else json.dumps(case["input"]["payload"]).encode("utf-8")
    )

    workflow_run_id = f"{suite_name(fixture_file)}-{case['id']}"
    canonical_id = f"can-{case['id']}"

    if expected.get("expected_error"):
        with pytest.raises((ParserFailureError, UnresolvedSemanticMappingError)) as excinfo:
            pipeline.run(
                payload_bytes,
                media_type=case["input"]["media_type"],
                source_metadata=case["input"]["source_metadata"],
                canonical_id=canonical_id,
                workflow_run_id=workflow_run_id,
                batch_id=f"batch-{suite_name(fixture_file)}",
            )
        assert expected["expected_error"] in str(excinfo.value)

        if expected["canonical_output"] is not None:
            canonical_event = next(
                event
                for event in pipeline.lineage_service.list_events()
                if event.workflow_run_id == workflow_run_id and event.event_name == "canonical_record.created"
            )
            assert canonical_event.metadata["transform_metadata"]["input_artifact_hash"]
            assert canonical_event.metadata["transform_metadata"]["rule_execution"]
            assert canonical_event.metadata["transform_metadata"]["validation_outcome"] in {"pass", "rejected"}
    else:
        result = pipeline.run(
            payload_bytes,
            media_type=case["input"]["media_type"],
            source_metadata=case["input"]["source_metadata"],
            canonical_id=canonical_id,
            workflow_run_id=workflow_run_id,
            batch_id=f"batch-{suite_name(fixture_file)}",
        )
        assert result.ingest_envelope.canonical_record.canonical_payload == expected["canonical_output"]
        assert result.semantic_assertion.state.value == expected["semantic_state"]

        duplicate_cfg = expected.get("duplicate_detection", {})
        if duplicate_cfg.get("rerun_same_payload_reuses_raw_artifact"):
            rerun = pipeline.run(
                payload_bytes,
                media_type=case["input"]["media_type"],
                source_metadata={**case["input"]["source_metadata"], "rerun": "true"},
                canonical_id=f"{canonical_id}-rerun",
                workflow_run_id=f"{workflow_run_id}-rerun",
                batch_id=f"batch-{suite_name(fixture_file)}",
            )
            assert rerun.ingest_envelope.raw_artifact.id == result.ingest_envelope.raw_artifact.id

    workflow_events = [
        event
        for event in pipeline.lineage_service.list_events()
        if event.workflow_run_id == workflow_run_id
    ]
    event_names = [event.event_name for event in workflow_events]
    for left, right in expected["lineage_edges"]:
        assert left in event_names, f"{case['id']} missing lineage node {left} from {fixture_file}"
        assert right in event_names, f"{case['id']} missing lineage node {right} from {fixture_file}"
        assert event_names.index(left) < event_names.index(right), f"{case['id']} has invalid edge {left}->{right}"


def suite_name(fixture_file: Path) -> str:
    return fixture_file.parent.name
