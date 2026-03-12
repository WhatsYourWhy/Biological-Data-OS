from __future__ import annotations

from scripts import release_gate_check


def test_release_gate_includes_conformance_matrix_command() -> None:
    command_group = release_gate_check.VALIDATION_COMMAND_GROUPS.get("conformance_matrix")
    assert command_group == [["python", "scripts/check_validation_matrix.py"]]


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
