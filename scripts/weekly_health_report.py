#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "docs" / "reports" / "weekly_health_latest.json"
OUT_MD = ROOT / "docs" / "reports" / "weekly_health_latest.md"


def run_check(name: str, command: list[str]) -> dict[str, object]:
    process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    output = ((process.stdout or "") + (process.stderr or "")).strip()
    return {
        "name": name,
        "command": " ".join(command),
        "passed": process.returncode == 0,
        "return_code": process.returncode,
        "output": output,
    }


def main() -> int:
    generated_at = datetime.now(tz=UTC).isoformat()
    checks = [
        run_check("Architecture health report", ["python", "scripts/architecture_health_report.py"]),
        run_check("Validation matrix guard", ["python", "scripts/check_validation_matrix.py"]),
        run_check("Boundary import guard", ["python", "scripts/check_boundaries.py"]),
        run_check("Stability scorecard", ["python", "scripts/stability_scorecard.py"]),
    ]

    overall = "PASS" if all(bool(check["passed"]) for check in checks) else "FAIL"
    report = {
        "generated_at": generated_at,
        "overall_status": overall,
        "checks": checks,
        "report_artifacts": [
            "docs/reports/architecture_health_latest.md",
            "docs/reports/architecture_health_latest.json",
            "docs/reports/stability_scorecard_latest.md",
            "docs/reports/stability_scorecard_latest.json",
        ],
    }
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Weekly Health Report",
        "",
        f"Generated at: `{generated_at}`",
        "",
        f"Overall status: **{overall}**",
        "",
        "## Check summary",
        "",
    ]
    for check in checks:
        marker = "✅" if check["passed"] else "❌"
        lines.append(f"- {marker} **{check['name']}** — `{check['command']}`")

    lines.extend(["", "## Raw output", ""])
    for check in checks:
        lines.extend([f"### {check['name']}", "```text", str(check["output"]) or "(no output)", "```", ""])

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
