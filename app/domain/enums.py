from enum import StrEnum


class RecordType(StrEnum):
    SOURCE = "source"
    INGEST = "ingest"
    CANONICAL = "canonical"
    SEMANTIC = "semantic"
    REVIEW = "review"
    LINEAGE = "lineage"


class SemanticState(StrEnum):
    ASSERTED = "asserted"
    CANONICALIZED = "canonicalized"
    INFERRED = "inferred"
    REJECTED = "rejected"
    BLOCKED = "blocked"


class ReviewStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    BLOCKED = "blocked"


class ReviewPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewClass(StrEnum):
    GOVERNANCE = "governance"
    QUALITY = "quality"
    POLICY = "policy"


class ReviewType(StrEnum):
    SEMANTIC_MAPPING = "semantic_mapping"
    INFERRED_PROMOTION = "inferred_promotion"
    ESCALATION = "escalation"


class ValidationOutcome(StrEnum):
    PASS = "pass"
    PASS_WITH_WARNINGS = "pass_with_warnings"
    QUARANTINED = "quarantined"
    REJECTED = "rejected"
    REVIEW_REQUIRED = "review_required"


class ValidationStage(StrEnum):
    TRANSPORT = "transport"
    STRUCTURAL_SCHEMA = "structural_schema"
    CANONICAL_VALIDITY = "canonical_validity"
    SEMANTIC_RESOLVABILITY = "semantic_resolvability"
    WORKFLOW_FITNESS = "workflow_fitness"
