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
