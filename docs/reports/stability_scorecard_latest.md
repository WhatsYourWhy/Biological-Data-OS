# Stability Scorecard

Generated at: `2026-03-11T02:56:11.011629+00:00`

Overall status: **PASS**

| Metric | Value | Threshold | Status |
|---|---:|---:|---|
| Defect reopen rate | 0.00% | ≤ 2.00% | ✅ Pass |
| Ingestion reliability | 100.00% | ≥ 99.90% | ✅ Pass |
| Ambiguity rate | 0.00% | ≤ 5.00% | ✅ Pass |
| Policy-denial correctness | 100.00% | ≥ 100.00% | ✅ Pass |

## Inputs
- Bug source: `docs/bug_backlog.md`
- Ingestion reliability + ambiguity rate: derived from `PipelineService` observability snapshot.
- Policy-denial correctness: `pytest -q tests/unit/test_policy_enforcement.py`.
