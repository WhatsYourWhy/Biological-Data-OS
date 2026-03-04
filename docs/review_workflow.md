# Review workflow

## Triggering conditions
A review task is opened when escalation trigger checks identify one or more of:

- ambiguous mapping (`ambiguous_mapping`)
- sensitive joins (`sensitive_join`)
- ontology conflict (`ontology_conflict`)
- submission-impacting workflows (`submission_impacting_workflow`)
- low-confidence inference (`low_confidence_inference`)

Trigger checks run before workflow execution finalization so escalation state is visible even when the semantic assertion itself is canonicalized.

## Task lifecycle
1. `ReviewService.open_task` validates task contract and creates `OPEN` task.
2. Lineage event `review_task.opened` is emitted.
3. Review task payload includes `reason_codes` and `candidate_evidence` for analyst context.
4. `ReviewService.resolve_task` validates actor/decision policy.
5. On success, task status becomes `RESOLVED`.
6. Lineage events:
   - `policy.review_resolution.evaluated`
   - `review_task.resolved`
   - semantic follow-on event (`semantic_assertion.approved`, `semantic_assertion.rejected`, or `semantic_assertion.reprocessed`)

## Decision controls
- Review actor must start with `reviewer:`.
- Allowed decisions are controlled by policy evaluator defaults (`approved`, `rejected`, `escalated`).

## Querying review queue
- API: `GET /review`
- Optional status filter via enum value.
- Observability metrics (escalation rate + approval/rejection outcomes): `GET /review/observability`.
