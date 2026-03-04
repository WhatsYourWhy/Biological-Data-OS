#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_MD = ROOT / "docs" / "reports" / "architecture_health_latest.md"
OUTPUT_JSON = ROOT / "docs" / "reports" / "architecture_health_latest.json"


@dataclass(frozen=True)
class CheckResult:
    name: str
    command: list[str]
    passed: bool
    output: str


def run_check(name: str, command: list[str]) -> CheckResult:
    process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    output = ((process.stdout or "") + (process.stderr or "")).strip()
    return CheckResult(name=name, command=command, passed=process.returncode == 0, output=output)


def main() -> int:
    checks = [
        run_check("Architecture invariants", ["pytest", "-q", "tests/architecture/test_invariants.py"]),
        run_check("Package boundaries", ["pytest", "-q", "tests/architecture/test_package_boundaries.py"]),
        run_check("Boundary import guard", ["python", "scripts/check_boundaries.py"]),
    ]
    generated_at = datetime.now(tz=UTC).isoformat()
    status = "PASS" if all(check.passed for check in checks) else "FAIL"

    report = {
        "generated_at": generated_at,
        "status": status,
        "checks": [
            {
                "name": check.name,
                "command": " ".join(check.command),
                "passed": check.passed,
                "output": check.output,
            }
            for check in checks
        ],
    }
    OUTPUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Architecture Health Report",
        "",
        f"Generated at: `{generated_at}`",
        "",
        f"Overall status: **{status}**",
        "",
        "## Check results",
        "",
    ]
    for check in checks:
        marker = "✅" if check.passed else "❌"
        lines.append(f"- {marker} **{check.name}** — `{ ' '.join(check.command) }`")
    lines.append("")
    lines.append("## Raw output")
    lines.append("")
    for check in checks:
        lines.append(f"### {check.name}")
        lines.append("```text")
        lines.append(check.output or "(no output)")
        lines.append("```")
        lines.append("")

    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
