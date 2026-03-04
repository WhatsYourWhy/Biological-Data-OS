from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.domain.enums import ValidationOutcome
from app.persistence.models import SemanticAssertionModel
from app.persistence.repositories._validation import require_non_empty


class SemanticRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_assertion(
        self,
        *,
        canonical_record_id,
        state: str,
        asserted_value: dict,
        canonicalized_value: dict | None = None,
        inferred_value: dict | None = None,
        rejected_reason: str | None = None,
        resolver_details: dict | None = None,
        resolver_version: str,
        rule_version: str,
        ontology_version: str,
        evidence: dict | None = None,
        policy_outcomes: list[dict] | None = None,
        validation_outcome: ValidationOutcome = ValidationOutcome.PASS,
        validation_stages: list[dict] | None = None,
        event_version: int = 1,
        assertion_id: str | None = None,
    ) -> SemanticAssertionModel:
        stable_assertion_id = assertion_id or str(uuid.uuid4())
        latest_assertion = (
            self.session.query(SemanticAssertionModel.assertion_version)
            .filter(SemanticAssertionModel.assertion_id == stable_assertion_id)
            .order_by(SemanticAssertionModel.assertion_version.desc())
            .limit(1)
            .one_or_none()
        )

        assertion = SemanticAssertionModel(
            assertion_id=stable_assertion_id,
            assertion_version=((latest_assertion[0] if latest_assertion else 0) + 1),
            canonical_record_id=canonical_record_id,
            state=state,
            asserted_value=asserted_value,
            canonicalized_value=canonicalized_value,
            inferred_value=inferred_value,
            rejected_reason=rejected_reason,
            resolver_details=resolver_details or {},
            resolver_version=require_non_empty(resolver_version, field_name="resolver_version"),
            rule_version=require_non_empty(rule_version, field_name="rule_version"),
            ontology_version=require_non_empty(ontology_version, field_name="ontology_version"),
            evidence={**(evidence or {}), "policy_outcomes": policy_outcomes or []},
            validation_outcome=validation_outcome.value,
            validation_stages=validation_stages or [],
            event_version=event_version,
        )
        self.session.add(assertion)
        self.session.flush()
        return assertion

    def list_assertions_for_canonical(self, canonical_record_id) -> list[SemanticAssertionModel]:
        return (
            self.session.query(SemanticAssertionModel)
            .filter(SemanticAssertionModel.canonical_record_id == canonical_record_id)
            .order_by(SemanticAssertionModel.assertion_id.asc(), SemanticAssertionModel.assertion_version.asc())
            .all()
        )
