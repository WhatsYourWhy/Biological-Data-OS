from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi import Response

from app.api.routes.health import _probe_runtime_dependencies, readiness_check
from app.services.interfaces import ArtifactRegistry
from app.services.raw_store import RawArtifact
from app.services.runtime import RuntimeContainer


class _FakeSession:
    pass


class _FailingArtifactRegistry(ArtifactRegistry):
    def store_raw_bytes(
        self,
        payload: bytes,
        *,
        media_type: str,
        source_metadata: dict[str, Any] | None = None,
    ) -> RawArtifact:
        raise RuntimeError("artifact registry unavailable")

    def get_payload(self, artifact: RawArtifact) -> bytes:  # pragma: no cover - unreachable when store fails
        raise AssertionError("should not be called")


class _AllowingGateway:
    def __init__(self, **_: object) -> None:
        self.lineage_service = SimpleNamespace(list_events=lambda event_prefix: [])

    def evaluate_ingest_access(self, *, source_metadata):  # noqa: ANN001
        return SimpleNamespace(allowed=True, reason_code=SimpleNamespace(value="allow"))


def _build_container(monkeypatch, tmp_path: Path, backend: str) -> RuntimeContainer:
    monkeypatch.setenv("RAW_STORE_BACKEND", backend)
    monkeypatch.setenv("REVIEW_RUNTIME_REPOSITORY", "memory")
    if backend == "filesystem":
        monkeypatch.setenv("RAW_STORE_PATH", str(tmp_path / "raw-store"))
    else:
        monkeypatch.delenv("RAW_STORE_PATH", raising=False)
    return RuntimeContainer()


def test_readiness_route_reports_healthy_dependencies_memory_backend(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr("app.api.routes.health.TrustPlaneGateway", _AllowingGateway)

    response = Response()
    payload = readiness_check(
        response=response,
        session=_FakeSession(),
        container=_build_container(monkeypatch, tmp_path, backend="memory"),
    )

    assert response.status_code == 200
    assert payload["status"] == "ready"
    assert payload["runtime"]["review_runtime_repository_mode"] == "memory"
    assert payload["database"]["status"] == "healthy"
    assert payload["migrations"]["status"] == "healthy"
    assert all(check["status"] == "healthy" for check in payload["dependencies"].values())


def test_readiness_route_reports_healthy_dependencies_filesystem_backend(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr("app.api.routes.health.TrustPlaneGateway", _AllowingGateway)

    response = Response()
    payload = readiness_check(
        response=response,
        session=_FakeSession(),
        container=_build_container(monkeypatch, tmp_path, backend="filesystem"),
    )

    assert response.status_code == 200
    assert payload["status"] == "ready"
    assert payload["runtime"]["review_runtime_repository_mode"] == "memory"
    assert payload["dependencies"]["artifact_registry"] == {"status": "healthy", "reason": ""}


def test_readiness_route_surfaces_unhealthy_failure_reason_memory_backend(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr("app.api.routes.health.TrustPlaneGateway", _AllowingGateway)

    container = _build_container(monkeypatch, tmp_path, backend="memory")
    container.artifact_registry = _FailingArtifactRegistry()

    response = Response()
    payload = readiness_check(response=response, session=_FakeSession(), container=container)

    assert response.status_code == 503
    assert payload["status"] == "not_ready"
    assert payload["runtime"]["review_runtime_repository_mode"] == "memory"
    assert payload["database"] == {"status": "healthy", "reason": ""}
    assert payload["dependencies"]["artifact_registry"] == {
        "status": "unhealthy",
        "reason": "artifact registry unavailable",
    }


def test_readiness_route_surfaces_unhealthy_failure_reason_filesystem_backend(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr("app.api.routes.health.TrustPlaneGateway", _AllowingGateway)

    container = _build_container(monkeypatch, tmp_path, backend="filesystem")
    container.artifact_registry = _FailingArtifactRegistry()

    response = Response()
    payload = readiness_check(response=response, session=_FakeSession(), container=container)

    assert response.status_code == 503
    assert payload["status"] == "not_ready"
    assert payload["runtime"]["review_runtime_repository_mode"] == "memory"
    assert payload["dependencies"]["artifact_registry"] == {
        "status": "unhealthy",
        "reason": "artifact registry unavailable",
    }


def test_probe_runtime_dependencies_uses_artifact_registry_interface(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.api.routes.health.TrustPlaneGateway", _AllowingGateway)
    container = _build_container(monkeypatch, tmp_path, backend="memory")
    assert not hasattr(container, "raw_store")

    checks = _probe_runtime_dependencies(container=container, session=_FakeSession())

    assert checks["artifact_registry"]["status"] == "healthy"
