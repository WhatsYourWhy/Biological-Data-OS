# Runbook: workflow timeout and retry storm

## Symptoms
- `workflow_timeout_rate` and `workflow_retry_rate` exceed thresholds.
- Frequent lineage events: `workflow_run.timeout`, `workflow_run.retry_scheduled`.

## Triage steps
1. Isolate affected workflow IDs and inspect semantic phase latency from observability traces.
2. Determine if timeouts map to one analyte family, connector, or deployment slice.
3. Verify worker saturation and thread pool starvation indicators.
4. Validate downstream dependencies used in semantic resolution.

## Recovery
- Temporarily raise timeout and lower max concurrency for stability.
- Disable problematic source family via policy gate if backlog growth threatens ingest durability.
- Ship deterministic-path optimization or rollback recent semantic resolver changes.
