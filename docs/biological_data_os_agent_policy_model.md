# Biological Data OS — Agent Policy Model

## Scope
Defines policy model for automated/assisted agent actions affecting ingestion, semantic assertions, review escalation, and trust decisions.

## Policy Actors and Responsibilities
- **Execution agent(s):** perform ingestion, enrichment, and recompute orchestration.
- **Policy evaluator:** `app/policy/evaluator.py` evaluates trust and safety policy outcomes.
- **Trust gateway:** `app/trust_plane/gateway.py` enforces policy checkpoints.
- **Human review fallback:** `app/services/review_service.py` manages escalations.

## Required Policy Input Fields
- `actor_type` (agent|human|service)
- `actor_id`
- `action_type`
- `subject_ref`
- `lineage_context`
- `risk_level`
- `requested_at`

## Required Policy Decision Fields
- `decision` (allow|deny|escalate)
- `policy_rule_id`
- `reason_code`
- `audit_ref`
- `expires_at` (optional)

## Invariants
- Denied actions must not mutate canonical or semantic persisted state.
- Escalated decisions must create review tasks with traceable policy context.
- Allowed decisions on semantic assertions require lineage completeness checks.
- All decisions are auditable and replayable.

## Test Expectations
- `tests/unit/test_policy_enforcement.py`
- `tests/unit/test_trust_policy_and_lineage_guards.py`
- `tests/integration/test_trust_audit_history.py`
- `tests/unit/test_tool_governance.py`

## Module Linkage and Outstanding Gaps
- **Current code linkage:**
  - policy core: `app/policy/evaluator.py`
  - trust boundary: `app/trust_plane/gateway.py`
  - governance surface: `app/control_plane/tool_governance.py`
- **Outstanding gaps:**
  - Need explicit policy DSL/versioning strategy documentation.
  - Need negative-test matrix for adversarial agent actions.
  - Need retention policy for trust audit histories in docs.

## Decision Log (Build Pack v3 Deviations)
1. **Deviation:** policy model combines agent and service actors in one schema.
   - **Reason:** current evaluator and trust gateway operate over shared action context.
2. **Deviation:** escalation is a first-class outcome, not just deny/allow.
   - **Reason:** repository already implements review workflow for ambiguous decisions.
3. **Deviation:** lineage completeness mandated before semantic allow decisions.
   - **Reason:** trust guarantees depend on replayable provenance.
