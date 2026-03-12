#!/usr/bin/env python3
"""Release gate validation helper.

Enforces mandatory release gates:
- automated validation thresholds
- migration verification
- trust-plane validation
- documentation completeness
- P0/P1 bug waiver policy
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

VALIDATION_COMMAND_GROUPS = {
    "conformance_matrix": [
        ["python", "scripts/check_validation_matrix.py"],
    ],
    "validation_suite": [
        ["pytest", "-q", "tests/integration", "tests/persistence", "tests/unit"],
    ],
    "contract_tests": [
        [
            "pytest",
            "-q",
            "tests/unit/test_contract_schemas.py",
            "tests/integration/test_api_endpoint_contracts.py",
            "tests/unit/test_api_route_coverage.py",
            "tests/unit/test_readiness_route.py",
        ],
    ],
    "replay_tests": [
        [
            "pytest",
            "-q",
            "tests/integration/test_replay_chain.py",
            "tests/unit/test_lineage_replay.py",
        ],
    ],
    "policy_lineage": [
        [
            "pytest",
            "-q",
            "tests/unit/test_trust_policy_and_lineage_guards.py",
            "tests/unit/test_policy_enforcement.py",
            "tests/unit/test_lineage_controls.py",
            "tests/integration/test_trust_audit_history.py",
        ],
    ],
    "migration_verification": [
        [
            "pytest",
            "-q",
            "tests/persistence/test_migrations.py",
            "tests/persistence/test_persistence_versioning.py",
        ],
    ],
}

MANDATORY_GATES = (
    "conformance_matrix",
    "contract_tests",
    "replay_tests",
    "migration_verification",
    "policy_lineage",
    "bug_threshold",
)

REQUIRED_DOCS = [
    "docs/release_checklist.md",
    "docs/validation_matrix.md",
    "docs/trust_plane_validation.md",
    "docs/current_release_scope.md",
]

REQUIRED_EVIDENCE_FILES = [
    "final-go-no-go.md",
    "validation-summary.md",
    "migration-verification.md",
    "trust-plane-validation.md",
    "bug-waivers.md",
    "stability-scorecard-review.md",
    "execution-confirmation.md",
    "release-evidence-checklist.md",
    "sign-off.md",
    "waivers.json",
]

OPEN_STATUS_MARKERS = {"open", "in progress", "todo", "blocked", "reopened"}
PLACEHOLDER_MARKERS = {"tbd", "pending"}
WAIVER_REQUIRED_FIELDS = ("id", "gate", "approver", "scope", "expires_on", "reason")


def run_command(cmd: list[str]) -> tuple[int, str]:
    process = subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    output = (process.stdout or "") + (process.stderr or "")
    return process.returncode, output


def parse_markdown_table(md_path: Path) -> list[dict[str, str]]:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    table_lines = [line for line in lines if line.startswith("|")]
    if len(table_lines) < 3:
        return []

    headers = [h.strip() for h in table_lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for line in table_lines[2:]:
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) != len(headers):
            continue
        rows.append(dict(zip(headers, cols, strict=True)))
    return rows


def check_bug_gate(backlog: Path) -> list[str]:
    rows = parse_markdown_table(backlog)
    failures: list[str] = []
    for row in rows:
        severity = row.get("Severity", "").upper()
        if not (severity.startswith("P0") or severity.startswith("P1")):
            continue

        status = row.get("Status", "").strip().lower()
        status_is_open = any(marker in status for marker in OPEN_STATUS_MARKERS)
        if not status_is_open:
            continue

        bug_id = row.get("Bug ID", "UNKNOWN")
        failures.append(
            f"{bug_id} is {row.get('Status', 'Open')} with severity {row.get('Severity', 'P1')}; release promotion is blocked until all P0/P1 issues are closed."
        )
    return failures


def load_waivers(version: str) -> tuple[dict[str, list[dict[str, str]]], list[str]]:
    waivers_path = ROOT / "docs" / "releases" / version / "waivers.json"
    if not waivers_path.exists():
        return {}, [f"Missing waiver registry: {waivers_path.relative_to(ROOT)}"]

    raw = json.loads(waivers_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return {}, ["Waiver registry must be a JSON array."]

    today = date.today()
    waivers_by_gate: dict[str, list[dict[str, str]]] = {}
    failures: list[str] = []

    for idx, waiver in enumerate(raw, start=1):
        if not isinstance(waiver, dict):
            failures.append(f"Waiver entry #{idx} is not an object.")
            continue

        missing = [field for field in WAIVER_REQUIRED_FIELDS if not str(waiver.get(field, "")).strip()]
        if missing:
            failures.append(f"Waiver entry #{idx} is missing required field(s): {', '.join(missing)}.")
            continue

        gate = str(waiver["gate"]).strip()
        expiry_raw = str(waiver["expires_on"]).strip()
        try:
            expiry = date.fromisoformat(expiry_raw)
        except ValueError:
            failures.append(
                f"Waiver {waiver.get('id', f'#{idx}')} has invalid expires_on date '{expiry_raw}' (expected YYYY-MM-DD)."
            )
            continue

        if expiry < today:
            failures.append(f"Waiver {waiver['id']} for gate '{gate}' expired on {expiry.isoformat()}.")
            continue

        if gate not in MANDATORY_GATES:
            failures.append(f"Waiver {waiver['id']} references unknown gate '{gate}'.")
            continue

        waivers_by_gate.setdefault(gate, []).append(waiver)

    return waivers_by_gate, failures


def check_doc_completeness(version: str) -> list[str]:
    failures: list[str] = []
    for relative_path in REQUIRED_DOCS:
        if not (ROOT / relative_path).exists():
            failures.append(f"Missing required document: {relative_path}")

    evidence_dir = ROOT / "docs" / "releases" / version
    if not evidence_dir.exists():
        failures.append(f"Missing release evidence directory: docs/releases/{version}")
        return failures

    for file_name in REQUIRED_EVIDENCE_FILES:
        if not (evidence_dir / file_name).exists():
            failures.append(f"Missing release evidence file: docs/releases/{version}/{file_name}")

    return failures


def check_signoff_completeness(version: str) -> list[str]:
    signoff_path = ROOT / "docs" / "releases" / version / "sign-off.md"
    if not signoff_path.exists():
        return [f"Missing release evidence file: docs/releases/{version}/sign-off.md"]

    failures: list[str] = []
    rows = parse_markdown_table(signoff_path)
    if not rows:
        return [f"Sign-off table missing or malformed: {signoff_path.relative_to(ROOT)}"]

    for row in rows:
        role = row.get("Role", "Unknown role")
        owner = row.get("Owner", "").strip()
        decision = row.get("Decision (Approve / Block)", "").strip()
        date = row.get("Date", "").strip()

        if not owner or owner.lower() in PLACEHOLDER_MARKERS:
            failures.append(f"{role}: unresolved approver in sign-off (Owner='{owner or '<empty>'}').")

        if not decision:
            failures.append(f"{role}: empty decision in sign-off.")
        elif decision.lower() in PLACEHOLDER_MARKERS:
            failures.append(f"{role}: unresolved decision in sign-off (Decision='{decision}').")

        if not date or date.lower() in PLACEHOLDER_MARKERS:
            failures.append(f"{role}: unresolved timestamp in sign-off (Date='{date or '<empty>'}').")

    signoff_text = signoff_path.read_text(encoding="utf-8")
    match = re.search(r"Final go/no-go:\s*(.+?)\.", signoff_text, flags=re.IGNORECASE)
    if not match:
        failures.append("Final go/no-go decision is missing from sign-off.")
    else:
        final_decision = match.group(1).strip()
        if not final_decision or final_decision.lower() in PLACEHOLDER_MARKERS:
            failures.append(
                f"Final go/no-go is unresolved in sign-off (Decision='{final_decision or '<empty>'}')."
            )

    return failures


def extract_pass_count(output: str) -> int:
    match = re.search(r"(\d+)\s+passed", output)
    return int(match.group(1)) if match else 0


def check_command_group(name: str, commands: list[list[str]]) -> list[str]:
    failures: list[str] = []
    for cmd in commands:
        rc, output = run_command(cmd)
        rendered = ' '.join(cmd)
        if rc != 0:
            failures.append(f"{name} failed for command: {rendered}")
            continue

        if cmd and cmd[0] == "pytest":
            pass_count = extract_pass_count(output)
            if pass_count <= 0:
                failures.append(
                    f"{name} did not report any passing tests for command: {rendered}"
                )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True, help="Release version label (e.g. v0.6.0)")
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip running pytest command groups and only enforce docs + bug gates.",
    )
    args = parser.parse_args()

    waivers_by_gate, waiver_errors = load_waivers(args.version)
    failures: list[str] = waiver_errors
    gate_failures: dict[str, list[str]] = {}

    if not args.skip_tests:
        for gate in MANDATORY_GATES:
            if gate == "bug_threshold":
                continue
            group = VALIDATION_COMMAND_GROUPS.get(gate)
            if not group:
                gate_failures.setdefault(gate, []).append(f"Missing command definition for mandatory gate '{gate}'.")
                continue
            gate_failures.setdefault(gate, []).extend(check_command_group(gate, group))

    failures.extend(check_doc_completeness(args.version))
    failures.extend(check_signoff_completeness(args.version))
    gate_failures.setdefault("bug_threshold", []).extend(check_bug_gate(ROOT / "docs" / "bug_backlog.md"))

    for gate, gate_specific_failures in gate_failures.items():
        if not gate_specific_failures:
            continue
        if waivers_by_gate.get(gate):
            continue
        failures.extend(gate_specific_failures)

    if failures:
        print("Release gates FAILED:")
        for failure in failures:
            print(f" - {failure}")
        return 1

    print("Release gates PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
