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
