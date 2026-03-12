# Review workflow

## Triggering conditions
A review task is opened when escalation trigger checks identify one or more of:

- ambiguous mapping (`ambiguous_mapping`)
- sensitive joins (`sensitive_join`)
- ontology conflict (`ontology_conflict`)
- submission-impacting workflows (`submission_impacting_workflow`)
- low-confidence inference (`low_confidence_inference`)

Trigger checks run before workflow execution finalization so escalation state is visible even when the semantic assertion itself is canonicalized.

## Review model
Review tasks include:

- `review_class` and `review_type` (for governance routing)
- `subject_ref` (canonical subject/reference being reviewed)
- `assignee` (queue owner or reviewer)
- `evidence_refs` (durable evidence pointers)
- structured resolution fields: `resolution_code`, `resolution_evidence_refs`
- audit impact links: `affects_canonical_version_refs`, `affects_semantic_version_refs`, `affects_lineage_event_refs`

## Task lifecycle
1. `ReviewService.open_task` validates task contract and creates `OPEN` task.
2. Lineage event `review_task.opened` is emitted.
3. Review task payload includes `reason_codes`, `candidate_evidence`, and `evidence_refs` for analyst context.
4. `ReviewService.resolve_task` validates actor/decision policy.
5. For inferred-to-canonical promotion reviews, policy blocks resolution unless handled through governed review path when triggers apply.
6. On success, task status becomes `RESOLVED` (or `REJECTED` for reject decisions).
7. Lineage events:
   - `policy.review_resolution.evaluated`
   - `policy.canonical_promotion.evaluated` (inferred promotion approvals)
   - `review_task.resolved`
   - semantic follow-on event (`semantic_assertion.approved`, `semantic_assertion.rejected`, `semantic_assertion.escalated`, or `semantic_assertion.reprocessed`)

## Decision controls
- Review actor must start with `reviewer:`.
- Allowed decisions are controlled by policy evaluator defaults (`approved`, `rejected`, `escalated`).
- Canonical writes with review triggers are restricted to governed path `review_governed_promotion`.

## Review SLA and queue operations
- **Triage SLA:** new `OPEN` tasks are assigned within 30 minutes.
- **Standard SLA:** `MEDIUM/HIGH` tasks resolved within 1 business day.
- **Critical SLA:** `CRITICAL` tasks resolved or escalated within 2 hours.
- **Queue ownership:** default assignee is `reviewer:queue`; queue managers reassign to named reviewers.
- **Queue sweep cadence:** run queue checks every 15 minutes and escalate overdue tasks.

### Queue operations
- List queue: `GET /review`
- Filter by status: `GET /review?status=open`
- Observability metrics (escalation rate + approval/rejection outcomes): `GET /review/observability`
- During resolution, always provide:
  - `resolution_code`
  - `resolution_evidence_refs`
  - affected canonical/semantic version refs when applicable


## Canonical-promotion review triggers (required review record)
Canonical promotion must be gated behind a resolved review record when semantic output is inferred or ambiguous.

Required triggers:
- `review_type=inferred_promotion` (semantic state `inferred`)
- `review_type=semantic_mapping` with ambiguous semantics (`reason` prefix `ambiguous_mapping:` or `reason_codes` including `ambiguous_mapping`)

For those triggers, `approved` resolution requires all of:
- `resolution_code`
- `resolution_evidence_refs` (non-empty)
- `affects_canonical_version_refs` (non-empty)
- `affects_semantic_version_refs` (non-empty)
- `affects_lineage_event_refs` (non-empty)

If any artifact is missing, promotion policy denies with `review_record_required` and canonical promotion cannot proceed.

## Resolution states
- `open`: task created and queued for reviewer assignment.
- `resolved`: reviewer action accepted (`approved`, `escalated`, or other valid non-rejected outcome).
- `rejected`: reviewer explicitly rejected promotion/mapping.

Each resolution event must link decisions to:
- affected canonical version refs
- affected semantic version refs
- affected lineage event refs
