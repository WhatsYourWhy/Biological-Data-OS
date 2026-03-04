from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.enums import ValidationOutcome, ValidationStage


@dataclass(frozen=True)
class ValidationResult:
    stage: ValidationStage
    outcome: ValidationOutcome
    reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage.value,
            "outcome": self.outcome.value,
            "reasons": list(self.reasons),
            "warnings": list(self.warnings),
        }


class ValidationPipeline:
    def validate_transport(self, *, payload: bytes, media_type: str) -> ValidationResult:
        reasons: list[str] = []
        warnings: list[str] = []
        if not payload:
            return ValidationResult(stage=ValidationStage.TRANSPORT, outcome=ValidationOutcome.REJECTED, reasons=("empty_payload",))
        if not media_type:
            return ValidationResult(stage=ValidationStage.TRANSPORT, outcome=ValidationOutcome.REJECTED, reasons=("missing_media_type",))
        if media_type != "application/json":
            warnings.append("non_json_transport")
        outcome = ValidationOutcome.PASS_WITH_WARNINGS if warnings else ValidationOutcome.PASS
        return ValidationResult(stage=ValidationStage.TRANSPORT, outcome=outcome, reasons=tuple(reasons), warnings=tuple(warnings))

    def validate_structural_schema(self, *, payload: dict[str, Any], schema_version: str) -> ValidationResult:
        if schema_version != "v1":
            return ValidationResult(
                stage=ValidationStage.STRUCTURAL_SCHEMA,
                outcome=ValidationOutcome.REJECTED,
                reasons=(f"unsupported_schema:{schema_version}",),
            )
        if not payload:
            return ValidationResult(
                stage=ValidationStage.STRUCTURAL_SCHEMA,
                outcome=ValidationOutcome.REJECTED,
                reasons=("empty_payload",),
            )
        return ValidationResult(stage=ValidationStage.STRUCTURAL_SCHEMA, outcome=ValidationOutcome.PASS)

    def validate_canonical_validity(self, *, canonical_payload: dict[str, Any], validation_issues: list[str] | None = None) -> ValidationResult:
        if not canonical_payload:
            return ValidationResult(
                stage=ValidationStage.CANONICAL_VALIDITY,
                outcome=ValidationOutcome.REJECTED,
                reasons=("empty_canonical_payload",),
            )
        issues = tuple(validation_issues or canonical_payload.get("validation_issues", []) or [])
        if issues:
            return ValidationResult(
                stage=ValidationStage.CANONICAL_VALIDITY,
                outcome=ValidationOutcome.PASS_WITH_WARNINGS,
                warnings=issues,
            )
        return ValidationResult(stage=ValidationStage.CANONICAL_VALIDITY, outcome=ValidationOutcome.PASS)

    def validate_semantic_resolvability(self, *, analyte: str, candidate_count: int) -> ValidationResult:
        if not analyte:
            return ValidationResult(
                stage=ValidationStage.SEMANTIC_RESOLVABILITY,
                outcome=ValidationOutcome.QUARANTINED,
                reasons=("missing_analyte",),
            )
        if candidate_count == 0:
            return ValidationResult(
                stage=ValidationStage.SEMANTIC_RESOLVABILITY,
                outcome=ValidationOutcome.QUARANTINED,
                reasons=(f"no_mapping:{analyte}",),
            )
        if candidate_count > 1:
            return ValidationResult(
                stage=ValidationStage.SEMANTIC_RESOLVABILITY,
                outcome=ValidationOutcome.REVIEW_REQUIRED,
                reasons=(f"ambiguous_mapping:{analyte}",),
            )
        return ValidationResult(stage=ValidationStage.SEMANTIC_RESOLVABILITY, outcome=ValidationOutcome.PASS)

    def validate_workflow_fitness(self, *, policy_allowed: bool, replay_matched: bool | None = None) -> ValidationResult:
        reasons: list[str] = []
        warnings: list[str] = []
        if not policy_allowed:
            return ValidationResult(
                stage=ValidationStage.WORKFLOW_FITNESS,
                outcome=ValidationOutcome.REJECTED,
                reasons=("policy_denied",),
            )
        if replay_matched is False:
            warnings.append("replay_mismatch")
        outcome = ValidationOutcome.PASS_WITH_WARNINGS if warnings else ValidationOutcome.PASS
        return ValidationResult(stage=ValidationStage.WORKFLOW_FITNESS, outcome=outcome, reasons=tuple(reasons), warnings=tuple(warnings))
