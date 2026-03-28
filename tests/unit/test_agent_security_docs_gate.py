from __future__ import annotations

from pathlib import Path

from scripts import check_agent_security_docs


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_agent_security_docs_gate_passes_with_actionable_docs(tmp_path) -> None:
    _write(
        tmp_path / "AGENTS.md",
        """# AGENTS.md

## Cursor Cloud specific instructions

Use `pip install -e '.[dev]'`, `pytest -q`, and `uvicorn app.main:app --reload`.
Use `docker compose up --build api` for containerized startup.
Add `~/.local/bin` to `PATH` when CLIs are unavailable.
""",
    )
    _write(
        tmp_path / "AGENT.md",
        """# AGENT.md

See `AGENTS.md` for full cloud-agent instructions.
""",
    )
    _write(
        tmp_path / "docker-compose.yml",
        """version: "3.9"
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
""",
    )
    _write(tmp_path / "Dockerfile", "FROM python:3.11-slim\n")
    _write(
        tmp_path / "README.md",
        """# README

Use `docker compose up --build api` for containerized startup.
""",
    )
    _write(
        tmp_path / "SECURITY.md",
        """# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| main | :white_check_mark: |
| v0.1.x | :white_check_mark: |
| < v0.1.0 | :x: |

## Reporting a Vulnerability

Report privately through https://github.com/WhatsYourWhy/Biological-Data-OS/security/advisories/new.
""",
    )

    original_root = check_agent_security_docs.ROOT
    check_agent_security_docs.ROOT = tmp_path
    try:
        failures = [
            *check_agent_security_docs.check_agent_docs(),
            *check_agent_security_docs.check_container_setup_docs(),
            *check_agent_security_docs.check_security_policy(),
        ]
    finally:
        check_agent_security_docs.ROOT = original_root

    assert failures == []


def test_agent_docs_gate_fails_when_agent_doc_is_missing(tmp_path) -> None:
    _write(
        tmp_path / "AGENT.md",
        """# AGENT.md

See `AGENTS.md` for full cloud-agent instructions.
""",
    )
    _write(
        tmp_path / "SECURITY.md",
        """# Security Policy

## Supported Versions
| Version | Supported |
| ------- | --------- |
| main | :white_check_mark: |

## Reporting a Vulnerability
Use https://example.com/security.
""",
    )

    original_root = check_agent_security_docs.ROOT
    check_agent_security_docs.ROOT = tmp_path
    try:
        failures = check_agent_security_docs.check_agent_docs()
    finally:
        check_agent_security_docs.ROOT = original_root

    assert any("Missing AGENTS.md" in failure for failure in failures)


def test_security_gate_fails_when_template_text_is_present(tmp_path) -> None:
    _write(
        tmp_path / "AGENTS.md",
        """# AGENTS.md

## Cursor Cloud specific instructions

Cloud-agent instructions live here with actionable setup steps for Cursor Cloud.
""",
    )
    _write(
        tmp_path / "SECURITY.md",
        """# Security Policy

## Supported Versions

Use this section to tell people about which versions of your project are currently being supported with security updates.

## Reporting a Vulnerability

Use this section to tell people how to report a vulnerability.
""",
    )

    original_root = check_agent_security_docs.ROOT
    check_agent_security_docs.ROOT = tmp_path
    try:
        failures = check_agent_security_docs.check_security_policy()
    finally:
        check_agent_security_docs.ROOT = original_root

    assert any("default template placeholder text" in failure for failure in failures)


def test_agent_pointer_must_reference_agents_doc_when_present(tmp_path) -> None:
    _write(
        tmp_path / "AGENTS.md",
        """# AGENTS.md

## Cursor Cloud specific instructions

Use `pip install -e '.[dev]'` and `pytest -q`.
""",
    )
    _write(
        tmp_path / "AGENT.md",
        """# AGENT.md

This file exists.
""",
    )
    _write(
        tmp_path / "SECURITY.md",
        """# Security Policy

## Supported Versions
| Version | Supported |
| ------- | --------- |
| main | :white_check_mark: |

## Reporting a Vulnerability
Use https://example.com/security.
""",
    )

    original_root = check_agent_security_docs.ROOT
    check_agent_security_docs.ROOT = tmp_path
    try:
        failures = check_agent_security_docs.check_agent_docs()
    finally:
        check_agent_security_docs.ROOT = original_root

    assert any("AGENT.md should reference AGENTS.md." in failure for failure in failures)


def test_container_setup_gate_fails_when_compose_has_no_dockerfile(tmp_path) -> None:
    _write(
        tmp_path / "AGENTS.md",
        """# AGENTS.md

## Cursor Cloud specific instructions

Use `docker compose up --build api` for containerized startup.
""",
    )
    _write(
        tmp_path / "README.md",
        """# README

Use `docker compose up --build api` for containerized startup.
""",
    )
    _write(
        tmp_path / "docker-compose.yml",
        """version: "3.9"
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
""",
    )

    original_root = check_agent_security_docs.ROOT
    check_agent_security_docs.ROOT = tmp_path
    try:
        failures = check_agent_security_docs.check_container_setup_docs()
    finally:
        check_agent_security_docs.ROOT = original_root

    assert any("Dockerfile is missing" in failure for failure in failures)
