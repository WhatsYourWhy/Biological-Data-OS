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


class ReviewStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"


class ReviewPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
