"""Data-plane boundary definitions.

Only data-plane modules may own canonical truth writes and persistence repositories.
"""

CANONICAL_WRITE_MODULES = (
    "app.services.ingest_service",
    "app.services.canonicalization_service",
    "app.persistence.repositories.canonical_repository",
)
