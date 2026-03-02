from app.services.lineage_service import LineageService
from app.services.review_service import ReviewService

lineage_service = LineageService()
review_service = ReviewService(lineage_service=lineage_service)
