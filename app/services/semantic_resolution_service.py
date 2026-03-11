from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Any

from app.domain.canonical import CanonicalRecord
from app.domain.enums import ReviewPriority, SemanticState, ValidationOutcome
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.rules import RuleEngine, RuleSpec, normalize_aliases
from app.services.contracts import SemanticAssertionContract
from app.services.validation_pipeline import ValidationPipeline
from app.services.schema_registry import validate_runtime_contract
from app.policy import PolicyContext
from app.trust_plane import TrustPlaneGateway


class SemanticResolutionService:
    def __init__(
        self,
        *,
        term_index: dict[str, list[str]] | None = None,
        rule_engine: RuleEngine | None = None,
        ranked_mapper: Callable[[dict[str, Any]], list[str]] | None = None,
        policy_evaluator=None,
        trust_plane: TrustPlaneGateway | None = None,
        validation_pipeline: ValidationPipeline | None = None,
    ) -> None:
        self.term_index = term_index or {
            "glucose": ["LOINC:2345-7"],
            "crp": ["LOINC:1988-5", "SNOMED:12345"],
        }
        self.rule_engine = rule_engine or RuleEngine(
            rules=[RuleSpec("normalize_aliases", "1.0.0", normalize_aliases)]
        )
        self.ranked_mapper = ranked_mapper or (lambda _payload: [])
        self.trust_plane = trust_plane or TrustPlaneGateway(policy_evaluator=policy_evaluator)
        self.validation_pipeline = validation_pipeline or ValidationPipeline()

    @lru_cache(maxsize=512)
    def _deterministic_candidates(self, analyte: str) -> tuple[str, ...]:
        return tuple(self.term_index.get(analyte, []))

    def _validate_contract(self, assertion: SemanticAssertion) -> None:
        validate_runtime_contract(
            "domain-payload-semantic-assertion",
            {
                "canonical_record_ref": str(assertion.canonical_record_ref),
                "state": assertion.state,
                "asserted_value": assertion.asserted_value,
                "canonicalized_value": assertion.canonicalized_value,
                "inferred_value": assertion.inferred_value,
                "rejected_reason": assertion.rejected_reason,
            },
        )
        SemanticAssertionContract(
            canonical_record_ref=assertion.canonical_record_ref,
            state=assertion.state,
            asserted_value=assertion.asserted_value,
            canonicalized_value=assertion.canonicalized_value,
            inferred_value=assertion.inferred_value,
            rejected_reason=assertion.rejected_reason,
        )

    def resolve(self, canonical_record: CanonicalRecord, *, source_metadata: dict[str, Any] | None = None) -> tuple[SemanticAssertion, ReviewTask | None]:
        transformed = self.rule_engine.run(canonical_record.canonical_payload).payload
        analyte = str(transformed.get("analyte", "")).strip().lower()

        source_metadata = source_metadata or {}
        policy_decision = self.trust_plane.evaluate_semantic_resolution(
            confidence=1.0,
            context=PolicyContext(
                tenant_id=str(source_metadata.get("tenant_id", canonical_record.canonical_payload.get("tenant_id", "default"))),
                data_policy_tier=str(source_metadata.get("data_policy_tier", canonical_record.canonical_payload.get("data_policy_tier", "controlled"))),
                context_of_use="workflow_mount",
                actor_id=str(source_metadata.get("actor", "workflow:semantic")),
            ),
        )
        candidates = self._deterministic_candidates(analyte)
        semantic_validation = self.validation_pipeline.validate_semantic_resolvability(
            analyte=analyte,
            candidate_count=len(candidates),
        )

        if not policy_decision.allowed:
            reason = f"policy_blocked:{policy_decision.reason_code.value}"
            assertion = SemanticAssertion(
                canonical_record_ref=canonical_record.id,
                state=SemanticState.BLOCKED,
                asserted_value=canonical_record.canonical_payload,
                rejected_reason=reason,
                validation_outcome=ValidationOutcome.REJECTED,
            )
            self._validate_contract(assertion)
            return assertion, None

        if len(candidates) == 1:
            assertion = SemanticAssertion(
                canonical_record_ref=canonical_record.id,
                state=SemanticState.CANONICALIZED,
                asserted_value=canonical_record.canonical_payload,
                validation_outcome=ValidationOutcome.PASS,
                canonicalized_value={
                    **transformed,
                    "semantic_code": candidates[0],
                    "policy": policy_decision.to_dict(),
                    "validation_outcome": semantic_validation.outcome.value,
                    "validation_stages": [semantic_validation.as_dict()],
                },
            )
            self._validate_contract(assertion)
            return assertion, None

        if len(candidates) > 1:
            reason = f"ambiguous_mapping:{analyte}"
            assertion = SemanticAssertion(
                canonical_record_ref=canonical_record.id,
                state=SemanticState.REJECTED,
                asserted_value=canonical_record.canonical_payload,
                rejected_reason=reason,
                validation_outcome=ValidationOutcome.REVIEW_REQUIRED,
            )
            self._validate_contract(assertion)
            review_task = ReviewTask(
                semantic_assertion_ref=assertion.id,
                priority=ReviewPriority.HIGH,
                reason=reason,
                validation_outcome=ValidationOutcome.REVIEW_REQUIRED,
            )
            return assertion, review_task

        ranked_candidates = self.ranked_mapper(transformed)
        if ranked_candidates:
            assertion = SemanticAssertion(
                canonical_record_ref=canonical_record.id,
                state=SemanticState.INFERRED,
                asserted_value=canonical_record.canonical_payload,
                validation_outcome=ValidationOutcome.PASS_WITH_WARNINGS,
                inferred_value={
                    **transformed,
                    "semantic_code": ranked_candidates[0],
                    "policy": policy_decision.to_dict(),
                    "validation_outcome": semantic_validation.outcome.value,
                    "validation_stages": [semantic_validation.as_dict()],
                },
            )
            self._validate_contract(assertion)
            return assertion, None

        reason = f"unresolved_semantic_mapping:{analyte}"
        assertion = SemanticAssertion(
            canonical_record_ref=canonical_record.id,
            state=SemanticState.BLOCKED,
            asserted_value=canonical_record.canonical_payload,
            rejected_reason=reason,
            validation_outcome=ValidationOutcome.QUARANTINED,
        )
        self._validate_contract(assertion)
        return assertion, None
