class PipelineError(Exception):
    """Base class for workflow pipeline failures."""


class SchemaUnknownError(PipelineError):
    pass


class ParserFailureError(PipelineError):
    pass


class ChecksumMismatchError(PipelineError):
    pass


class UnresolvedSemanticMappingError(PipelineError):
    pass


class PolicyCheckFailedError(PipelineError):
    pass


class CanonicalPromotionBlockedError(PipelineError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(f"canonical_promotion_blocked:{reason_code}")
        self.reason_code = reason_code


class LineageCompletenessError(PipelineError):
    pass


class LineageEventTypeError(PipelineError):
    pass


class AppendOnlyViolationError(PipelineError):
    pass
