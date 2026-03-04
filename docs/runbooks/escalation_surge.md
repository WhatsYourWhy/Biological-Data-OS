# Runbook: agent escalation surge

## Symptoms
- `agent_escalation_rate` breaches threshold.
- Spike in `workflow_run.agent_escalated` and `review_task.opened` events.
- Review queue depth increases faster than reviewer throughput.

## Operational thresholds
- **Warn**: `agent_escalation_rate >= 0.20` over 10 minutes.
- **Critical**: `agent_escalation_rate >= 0.35` over 10 minutes.
- **Queue saturation**: open review tasks exceed 2x normal hourly baseline.

## Triage steps
1. Segment escalations by reason code (`ambiguous_mapping`, `sensitive_join`, `submission_impacting_workflow`, etc.).
2. Correlate with `ambiguity_rate` and canonical rejection trend.
3. Check if a new source adapter introduced unstable analyte aliases or missing units.
4. Verify reviewer queue depth and SLA impact.
5. Confirm each escalated workflow produced at most one `review_task.opened` event.

## Fallback behavior
- Keep workflow idempotency keys enabled to prevent duplicate review-task creation during retries/reruns.
- Prioritize policy-driven escalations; defer low-impact ambiguity cohorts to batch review.
- If capacity is constrained, temporarily lower escalation sensitivity for non-critical sources and preserve blocked/high-risk paths.
- Re-route repeated duplicate ingests with same idempotency key to cached semantic outcomes instead of opening new tasks.

## Recovery
- Patch deterministic alias/unit rules for top offending analytes.
- Add temporary review routing to increase responder capacity.
- If escalation reason is policy-driven, confirm whether policy rollout should be paused.
- Reprocess high-value blocked items once fix is validated.
