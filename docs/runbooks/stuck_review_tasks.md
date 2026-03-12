# Runbook: stuck review tasks

## Symptoms
- Review queue appears to grow without resolution.
- Tasks stay `OPEN`.
- Resolution attempts fail with policy errors.

## Triage steps
1. List open review tasks:
   ```bash
   curl 'http://127.0.0.1:8000/review/?status=open'
   ```
2. Identify task IDs and related semantic assertions.
3. Inspect lineage by workflow:
   ```bash
   curl 'http://127.0.0.1:8000/lineage/?workflow_run_id=<workflow_run_id>'
   ```
4. Check resolution policy denials:
   - `policy.review_resolution.evaluated` with `allowed=false`
   - reason codes such as `review_actor_unauthorized` or `review_decision_invalid`.

## Recovery
- Use valid actor format (`reviewer:<id>`).
- Use allowed decision values configured by policy evaluator.
- Re-run resolution with corrected policy input.

## Notes
Because default review state is in-memory, process restarts can reset queue state in local/dev deployments.

## Retry storms and stuck-workflow interplay
- During retry storms, repeated workflow attempts can repeatedly hit the same semantic assertion; with dedup guards this should emit `review_task.duplicate_detected` rather than opening new tasks.
- If duplicate detection is absent and open task count grows linearly with retries, pause reruns and enforce idempotency keys before draining the queue.
- For workflows that appear stuck without terminal events, inspect lineage for missing `workflow_run.completed|workflow_run.blocked|workflow_run.failed`; quarantine and replay once downstream latency stabilizes.
