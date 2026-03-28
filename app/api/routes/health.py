from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.lineage_service import LineageService
from app.services.runtime import RuntimeContainer, get_request_session, get_runtime_container
from app.trust_plane.gateway import TrustPlaneGateway

router = APIRouter()
PROJECT_ROOT = Path(__file__).resolve().parents[3]


@router.get("/health")
def health_check(container: RuntimeContainer = Depends(get_runtime_container)) -> dict[str, Any]:
    return {
        "status": "ok",
        "runtime": {"review_runtime_repository_mode": container.review_runtime_repository_mode},
    }


def _probe_database(session: Session) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - runtime guard rail
        return {"status": "unhealthy", "reason": str(exc)}
    return {"status": "healthy", "reason": ""}


def _probe_migrations(session: Session) -> dict[str, str]:
    try:
        alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
        alembic_config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
        script = ScriptDirectory.from_config(alembic_config)

        current_revision = MigrationContext.configure(session.connection()).get_current_revision()
        expected_revision = script.get_current_head()
        if current_revision != expected_revision:
            return {
                "status": "unhealthy",
                "reason": f"migration head mismatch: current={current_revision}, expected={expected_revision}",
            }
    except Exception as exc:  # pragma: no cover - runtime guard rail
        return {"status": "unhealthy", "reason": str(exc)}
    return {"status": "healthy", "reason": ""}


def _probe_runtime_dependencies(container: RuntimeContainer, session: Session) -> dict[str, dict[str, str]]:
    checks: dict[str, dict[str, str]] = {}
    artifact_registry = container.artifact_registry

    try:
        artifact = artifact_registry.store_raw_bytes(
            b"readiness-check",
            media_type="text/plain",
            source_metadata={"probe": "ready"},
        )
        if artifact_registry.get_payload(artifact) != b"readiness-check":
            raise ValueError("artifact registry payload mismatch")
        checks["artifact_registry"] = {"status": "healthy", "reason": ""}
    except Exception as exc:  # pragma: no cover - runtime guard rail
        checks["artifact_registry"] = {"status": "unhealthy", "reason": str(exc)}

    try:
        container.observability_service.metrics()
        checks["observability"] = {"status": "healthy", "reason": ""}
    except Exception as exc:  # pragma: no cover - runtime guard rail
        checks["observability"] = {"status": "unhealthy", "reason": str(exc)}

    try:
        gateway = TrustPlaneGateway(lineage_service=LineageService(session=session))
        decision = gateway.evaluate_ingest_access(source_metadata={"source": "readiness"})
        if not decision.allowed:
            raise ValueError(f"policy evaluator denied ingest access: {decision.reason_code.value}")
        gateway.lineage_service.list_events(event_prefix="workflow_run.")
        checks["trust_gateway"] = {"status": "healthy", "reason": ""}
    except Exception as exc:  # pragma: no cover - runtime guard rail
        checks["trust_gateway"] = {"status": "unhealthy", "reason": str(exc)}

    return checks


@router.get("/ready")
def readiness_check(
    response: Response,
    session: Session = Depends(get_request_session),
    container: RuntimeContainer = Depends(get_runtime_container),
) -> dict[str, Any]:
    database = _probe_database(session)
    migrations = _probe_migrations(session)
    dependencies = _probe_runtime_dependencies(container, session)

    has_dependency_failure = any(check["status"] != "healthy" for check in dependencies.values())
    is_ready = (
        database["status"] == "healthy"
        and migrations["status"] == "healthy"
        and not has_dependency_failure
    )

    response.status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if is_ready else "not_ready",
        "runtime": {"review_runtime_repository_mode": container.review_runtime_repository_mode},
        "database": database,
        "migrations": migrations,
        "dependencies": dependencies,
    }
