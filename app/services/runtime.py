from app.services.lineage_service import LineageService
from app.services.observability_service import ObservabilityService
from app.services.pipeline_service import PipelineService
from app.services.review_service import ReviewService

lineage_service = LineageService()
observability_service = ObservabilityService()
review_service = ReviewService(lineage_service=lineage_service, observability_service=observability_service)
pipeline_service = PipelineService(
    lineage_service=lineage_service,
    review_service=review_service,
    observability_service=observability_service,
)
