from __future__ import annotations

from typing import Any

from app.domain.canonical import CanonicalRecord
from app.domain.enums import ReviewPriority, SemanticState
from app.domain.review import ReviewTask
from app.domain.semantic import SemanticAssertion
from app.rules import RuleEngine, RuleSpec, normalize_aliases


class SemanticResolutionService:
    def __init__(self, *, term_index: dict[str, list[str]] | None = None, rule_engine: RuleEngine | None = None) -> None:
        self.term_index = term_index or {
            "glucose": ["LOINC:2345-7"],
            "crp": ["LOINC:1988-5", "SNOMED:12345"],
        }
        self.rule_engine = rule_engine or RuleEngine(
            rules=[RuleSpec("normalize_aliases", "1.0.0", normalize_aliases)]
        )

    def resolve(
        self,
        canonical_record: CanonicalRecord,
    ) -> tuple[SemanticAssertion, ReviewTask | None]:
        transformed = self.rule_engine.run(canonical_record.canonical_payload).payload
        analyte = str(transformed.get("analyte", "")).strip().lower()
        candidates = self.term_index.get(analyte, [])

        if len(candidates) == 1:
            assertion = SemanticAssertion(
                canonical_record_ref=canonical_record.id,
                state=SemanticState.CANONICALIZED,
                asserted_value=canonical_record.canonical_payload,
                canonicalized_value={
                    **transformed,
                    "semantic_code": candidates[0],
                },
            )
            return assertion, None

        reason = (
            f"ambiguous_mapping:{analyte}" if len(candidates) > 1 else f"no_mapping:{analyte}"
        )
        assertion = SemanticAssertion(
            canonical_record_ref=canonical_record.id,
            state=SemanticState.REJECTED,
            asserted_value=canonical_record.canonical_payload,
            rejected_reason=reason,
        )
        review_task = ReviewTask(
            semantic_assertion_ref=assertion.id,
            priority=ReviewPriority.HIGH if len(candidates) > 1 else ReviewPriority.MEDIUM,
            reason=reason,
        )
        return assertion, review_task
