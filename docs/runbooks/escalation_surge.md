# Runbook: agent escalation surge

## Symptoms
- `agent_escalation_rate` breaches threshold.
- Spike in `workflow_run.agent_escalated` and `review_task.opened` events.

## Triage steps
1. Segment escalations by reason code (`ambiguous_mapping`, `sensitive_join`, `submission_impacting_workflow`, etc.).
2. Correlate with `ambiguity_rate` and canonical rejection trend.
3. Check if a new source adapter introduced unstable analyte aliases or missing units.
4. Verify reviewer queue depth and SLA impact.

## Recovery
- Patch deterministic alias/unit rules for top offending analytes.
- Add temporary review routing to increase responder capacity.
- If escalation reason is policy-driven, confirm whether policy rollout should be paused.
- Reprocess high-value blocked items once fix is validated.
