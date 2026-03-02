# Review workflow

## Triggering conditions
A review task is opened when semantic resolution returns an ambiguous mapping (`SemanticState.REJECTED` + reason `ambiguous_mapping:*`).

## Task lifecycle
1. `ReviewService.open_task` validates task contract and creates `OPEN` task.
2. Lineage event `review_task.opened` is emitted.
3. `ReviewService.resolve_task` validates actor/decision policy.
4. On success, task status becomes `RESOLVED`.
5. Lineage events:
   - `policy.review_resolution.evaluated`
   - `review_task.resolved`
   - semantic follow-on event (`semantic_assertion.approved`, `semantic_assertion.rejected`, or `semantic_assertion.reprocessed`)

## Decision controls
- Review actor must start with `reviewer:`.
- Allowed decisions are controlled by policy evaluator defaults (`approved`, `rejected`, `escalated`).

## Querying review queue
- API: `GET /review`
- Optional status filter via enum value.
