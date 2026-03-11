#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX_PATH = ROOT / "docs" / "validation_matrix.md"

REQUIRED_IDS = {
    "V2-SEM-001",
    "V2-LIN-001",
    "V2-LIN-002",
    "V2-RAW-001",
    "V2-REP-001",
    "V2-RET-001",
    "V2-RET-002",
    "V3-RAW-001",
    "V3-DET-001",
    "V3-SEM-001",
    "V3-LIN-001",
    "V3-CONF-001",
}
ALLOWED_STATUS = {"VERIFIED", "DEVIATION_ACCEPTED"}
EMPTY_MARKERS = {"", "-", "tbd", "todo", "unowned", "unverified", "n/a"}


def _parse_markdown_table(path: Path) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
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


def _is_empty(value: str) -> bool:
    return value.strip().lower() in EMPTY_MARKERS


def validate_matrix(path: Path = MATRIX_PATH) -> list[str]:
    if not path.exists():
        return [f"missing matrix file: {path.relative_to(ROOT)}"]

    rows = _parse_markdown_table(path)
    if not rows:
        return [f"no markdown matrix rows parsed from {path.relative_to(ROOT)}"]

    by_id = {row.get("Requirement ID", ""): row for row in rows}
    failures: list[str] = []

    for requirement_id in sorted(REQUIRED_IDS):
        row = by_id.get(requirement_id)
        if row is None:
            failures.append(f"missing required conformance row: {requirement_id}")
            continue

        impl_owners = row.get("Implementation owner(s)", "")
        verification_owners = row.get("Verification owner(s)", "")
        status = row.get("Status", "").strip()
        notes = row.get("Notes / decision", "")

        if _is_empty(impl_owners):
            failures.append(f"{requirement_id}: implementation owner(s) unowned")
        if _is_empty(verification_owners):
            failures.append(f"{requirement_id}: verification owner(s) unverified")
        if status not in ALLOWED_STATUS:
            failures.append(f"{requirement_id}: invalid status '{status}'")
        if status == "DEVIATION_ACCEPTED" and "docs/decisions/" not in notes:
            failures.append(f"{requirement_id}: deviation rows must reference docs/decisions/*.md")

    return failures


def main() -> int:
    failures = validate_matrix()
    if failures:
        for failure in failures:
            print(f"ERROR: {failure}")
        return 1

    print("validation matrix check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
