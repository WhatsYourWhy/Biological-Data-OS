from __future__ import annotations

import json

from scripts import release_gate_check


def test_release_gate_includes_conformance_matrix_command() -> None:
    command_group = release_gate_check.VALIDATION_COMMAND_GROUPS.get("conformance_matrix")
    assert command_group == [["python", "scripts/check_validation_matrix.py"]]


def test_release_gate_includes_replay_tests_command_group() -> None:
    command_group = release_gate_check.VALIDATION_COMMAND_GROUPS.get("replay_tests")
    assert command_group == [["pytest", "-q", "tests/integration/test_replay_chain.py", "tests/unit/test_lineage_replay.py"]]


def test_check_command_group_accepts_non_pytest_success() -> None:
    def fake_run_command(_cmd: list[str]) -> tuple[int, str]:
        return 0, "validation matrix check passed"

    original = release_gate_check.run_command
    release_gate_check.run_command = fake_run_command
    try:
        failures = release_gate_check.check_command_group(
            "conformance_matrix",
            [["python", "scripts/check_validation_matrix.py"]],
        )
    finally:
        release_gate_check.run_command = original

    assert failures == []


def test_load_waivers_requires_explicit_approver_scope_and_expiry(tmp_path) -> None:
    version = "v9.9.9"
    release_dir = tmp_path / "docs" / "releases" / version
    release_dir.mkdir(parents=True)
    waivers_path = release_dir / "waivers.json"
    waivers_path.write_text(
        json.dumps(
            [
                {
                    "id": "W-001",
                    "gate": "bug_threshold",
                    "approver": "",
                    "scope": "",
                    "expires_on": "",
                    "reason": "temporary",
                }
            ]
        ),
        encoding="utf-8",
    )

    original_root = release_gate_check.ROOT
    release_gate_check.ROOT = tmp_path
    try:
        _waivers, failures = release_gate_check.load_waivers(version)
    finally:
        release_gate_check.ROOT = original_root

    assert any("approver" in failure for failure in failures)
    assert any("scope" in failure for failure in failures)
    assert any("expires_on" in failure for failure in failures)
