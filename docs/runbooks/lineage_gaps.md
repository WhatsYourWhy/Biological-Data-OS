# Runbook: lineage gaps

## Symptoms
- Expected critical events are missing for a workflow.
- Audit export is incomplete for required transitions.

## Triage steps
1. Export full workflow bundle:
   ```bash
   curl 'http://127.0.0.1:8000/lineage/audit-export/<workflow_run_id>'
   ```
2. Compare events to expected minimum chain:
   - `workflow_run.started`
   - `raw_artifact.stored`
   - `ingest.received`
   - `canonical_record.created`
   - `semantic_assertion.created`
   - terminal (`workflow_run.completed` or `workflow_run.blocked`)
3. Verify action-level completeness guards in service path (ingest/pipeline/review).
4. Check if failure path raised before event emission.

## Recovery
- Re-run workflow once root cause is fixed.
- Backfill missing derived artifacts only via append-only events (no mutation of prior lineage rows).
- Add/adjust automated tests if a code path bypassed expected event emission.
