# Runbook: workflow timeout and retry storm

## Symptoms
- `workflow_timeout_rate` and `workflow_retry_rate` exceed thresholds.
- Frequent lineage events: `workflow_run.timeout`, `workflow_run.retry_scheduled`.
- `semantic_assertion.created` appears with high `attempt` values for the same workflow.
- Duplicate-guard events (`pipeline.duplicate_detected`, `ingest.duplicate_detected`, `review_task.duplicate_detected`) spike as retries/reruns converge on the same idempotency key.

## Operational thresholds
- **Warn**: `workflow_timeout_rate >= 0.03` over 5 minutes.
- **Critical**: `workflow_timeout_rate >= 0.08` over 5 minutes.
- **Retry storm trigger**: `workflow_retry_rate >= 0.05` and timeout rate above warning threshold.
- **Escalate on-call** when timeout + retry rates remain above warn for 15 consecutive minutes.

## Triage steps
1. Isolate affected workflow IDs and inspect semantic phase latency from observability traces.
2. Determine if timeouts map to one analyte family, connector, or deployment slice.
3. Verify worker saturation and thread pool starvation indicators.
4. Validate downstream dependencies used in semantic resolution.
5. Confirm lineage consistency: each timeout should have a paired retry event until terminal outcome.
6. Verify idempotency-key hygiene: retries for the same payload should reuse key; materially different payloads must mint a new key.
7. If review queue grows, verify each semantic assertion has at most one open review task (`review_task.duplicate_detected` indicates dedup is working).

## Fallback behavior
- Keep `max_retries` at `1` during incident response to bound duplicate compute.
- Preserve attempt lineage (`attempt` metadata) and do not drop timeout events; this supports replay and RCA.
- Keep workflow and ingest idempotency keys enabled so reruns collapse to cached results instead of duplicating assertions/reviews.
- Treat `review_task.duplicate_detected` as expected during storms; investigate only if `review_task.opened` rises faster than unique semantic assertions.
- If resolver latency is pathological, route workflows through deterministic fallback (no ranked inference) until rate stabilizes.
- If retries still fail, allow workflow to fail fast and quarantine for replay instead of increasing retries unbounded.

## Recovery
- Temporarily raise timeout and lower max concurrency for stability.
- Disable problematic source family via policy gate if backlog growth threatens ingest durability.
- Ship deterministic-path optimization or rollback recent semantic resolver changes.
