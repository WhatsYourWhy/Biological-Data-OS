from __future__ import annotations

from fastapi import Response

from app.api.routes.health import readiness_check
from app.services.runtime import RuntimeContainer


class _FakeSession:
    pass


def test_readiness_route_reports_healthy_dependencies(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_runtime_dependencies",
        lambda container, session: {
            "raw_store": {"status": "healthy", "reason": ""},
            "observability": {"status": "healthy", "reason": ""},
            "trust_gateway": {"status": "healthy", "reason": ""},
        },
    )

    response = Response()
    payload = readiness_check(response=response, session=_FakeSession(), container=RuntimeContainer())

    assert response.status_code == 200
    assert payload["status"] == "ready"
    assert payload["database"]["status"] == "healthy"
    assert payload["migrations"]["status"] == "healthy"
    assert all(check["status"] == "healthy" for check in payload["dependencies"].values())


def test_readiness_route_surfaces_unhealthy_failure_reason(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.health._probe_database",
        lambda session: {"status": "unhealthy", "reason": "database timeout"},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_migrations",
        lambda session: {"status": "healthy", "reason": ""},
    )
    monkeypatch.setattr(
        "app.api.routes.health._probe_runtime_dependencies",
        lambda container, session: {
            "raw_store": {"status": "healthy", "reason": ""},
            "observability": {"status": "unhealthy", "reason": "metrics backend unavailable"},
            "trust_gateway": {"status": "healthy", "reason": ""},
        },
    )

    response = Response()
    payload = readiness_check(response=response, session=_FakeSession(), container=RuntimeContainer())

    assert response.status_code == 503
    assert payload["status"] == "not_ready"
    assert payload["database"] == {"status": "unhealthy", "reason": "database timeout"}
    assert payload["dependencies"]["observability"] == {
        "status": "unhealthy",
        "reason": "metrics backend unavailable",
    }
