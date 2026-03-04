#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.pipeline_service import PipelineService
BUG_BACKLOG = ROOT / "docs" / "bug_backlog.md"
OUT_JSON = ROOT / "docs" / "reports" / "stability_scorecard_latest.json"
OUT_MD = ROOT / "docs" / "reports" / "stability_scorecard_latest.md"


@dataclass(frozen=True)
class ScoreMetric:
    name: str
    value: float
    threshold: float
    direction: str
    unit: str

    @property
    def passing(self) -> bool:
        if self.direction == "max":
            return self.value <= self.threshold
        return self.value >= self.threshold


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


def defect_reopen_rate() -> float:
    rows = _parse_markdown_table(BUG_BACKLOG)
    if not rows:
        return 0.0

    reopened = 0
    for row in rows:
        status = row.get("Status", "").strip().lower()
        if "reopen" in status:
            reopened += 1
    return reopened / len(rows)


def _exercise_pipeline() -> dict[str, float | int]:
    pipeline = PipelineService()

    for idx in range(12):
        analyte = "glucose"
        payload = {
            "sample_id": f"S-{idx}",
            "subject_id": f"P-{idx}",
            "analyte": analyte,
            "value": 4.2,
            "unit": "mg/l",
        }
        pipeline.run(
            json.dumps(payload).encode("utf-8"),
            media_type="application/json",
            source_metadata={"source": "weekly-health"},
            canonical_id=f"can-weekly-{idx}",
            workflow_run_id=f"wf-weekly-{idx}",
            batch_id="batch-weekly-health",
        )

    return pipeline.observability_metrics()


def policy_denial_correctness() -> tuple[float, str]:
    cmd = ["pytest", "-q", "tests/unit/test_policy_enforcement.py"]
    process = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=False)
    output = (process.stdout or "") + (process.stderr or "")
    if process.returncode != 0:
        return 0.0, output.strip()

    passed = re.search(r"(\d+)\s+passed", output)
    if not passed:
        return 0.0, output.strip()
    passed_count = int(passed.group(1))
    return 1.0 if passed_count > 0 else 0.0, output.strip()


def format_pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def main() -> int:
    generated_at = datetime.now(tz=UTC).isoformat()
    obs = _exercise_pipeline()
    policy_correctness, policy_output = policy_denial_correctness()

    metrics = [
        ScoreMetric("Defect reopen rate", defect_reopen_rate(), 0.02, "max", "ratio"),
        ScoreMetric("Ingestion reliability", float(obs.get("ingest_durability_rate", 0.0)), 0.999, "min", "ratio"),
        ScoreMetric("Ambiguity rate", float(obs.get("ambiguity_rate", 0.0)), 0.05, "max", "ratio"),
        ScoreMetric("Policy-denial correctness", policy_correctness, 1.0, "min", "ratio"),
    ]

    overall = "PASS" if all(metric.passing for metric in metrics) else "FAIL"
    report = {
        "generated_at": generated_at,
        "overall_status": overall,
        "metrics": [
            {
                "name": metric.name,
                "value": metric.value,
                "threshold": metric.threshold,
                "direction": metric.direction,
                "unit": metric.unit,
                "passing": metric.passing,
            }
            for metric in metrics
        ],
        "observability_snapshot": obs,
        "policy_denial_test_output": policy_output,
    }

    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Stability Scorecard",
        "",
        f"Generated at: `{generated_at}`",
        "",
        f"Overall status: **{overall}**",
        "",
        "| Metric | Value | Threshold | Status |",
        "|---|---:|---:|---|",
    ]
    for metric in metrics:
        status = "✅ Pass" if metric.passing else "❌ Fail"
        comparator = "≤" if metric.direction == "max" else "≥"
        lines.append(
            f"| {metric.name} | {format_pct(metric.value)} | {comparator} {format_pct(metric.threshold)} | {status} |"
        )

    lines.extend(
        [
            "",
            "## Inputs",
            f"- Bug source: `{BUG_BACKLOG.relative_to(ROOT)}`",
            "- Ingestion reliability + ambiguity rate: derived from `PipelineService` observability snapshot.",
            "- Policy-denial correctness: `pytest -q tests/unit/test_policy_enforcement.py`.",
        ]
    )

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
