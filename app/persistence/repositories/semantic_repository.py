from __future__ import annotations

from sqlalchemy.orm import Session

from app.persistence.models import SemanticAssertionModel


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
        evidence: dict | None = None,
        event_version: int = 1,
    ) -> SemanticAssertionModel:
        assertion = SemanticAssertionModel(
            canonical_record_id=canonical_record_id,
            state=state,
            asserted_value=asserted_value,
            canonicalized_value=canonicalized_value,
            inferred_value=inferred_value,
            rejected_reason=rejected_reason,
            resolver_details=resolver_details or {},
            resolver_version=resolver_version,
            rule_version=rule_version,
            evidence=evidence or {},
            event_version=event_version,
        )
        self.session.add(assertion)
        self.session.flush()
        return assertion

    def list_assertions_for_canonical(self, canonical_record_id) -> list[SemanticAssertionModel]:
        return (
            self.session.query(SemanticAssertionModel)
            .filter(SemanticAssertionModel.canonical_record_id == canonical_record_id)
            .all()
        )
