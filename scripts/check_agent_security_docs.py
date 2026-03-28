#!/usr/bin/env python3
"""Validate AGENTS.md and SECURITY.md release-gate requirements."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECURITY_TEMPLATE_MARKERS = (
    "Use this section to tell people about which versions of your project are currently being supported with security updates.",
    "Use this section to tell people how to report a vulnerability.",
    "Tell them where to go, how often they can expect to get an update on a reported vulnerability, what to expect if the vulnerability is accepted or declined, etc.",
)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check_agent_docs() -> list[str]:
    failures: list[str] = []
    agents_doc = ROOT / "AGENTS.md"
    if not agents_doc.exists():
        failures.append("Missing AGENTS.md.")
        return failures

    content = _read_text(agents_doc).strip()
    if len(content) < 80:
        failures.append("AGENTS.md is too short to be actionable guidance.")

    lower = content.lower()
    if "cursor cloud specific instructions" not in lower and "cloud-agent" not in lower:
        failures.append(
            "AGENTS.md should include cloud-agent execution guidance (e.g., Cursor Cloud instructions)."
        )

    # If AGENT.md exists as a compatibility pointer, ensure it references AGENTS.md.
    agent_doc = ROOT / "AGENT.md"
    if agent_doc.exists():
        agent_content = _read_text(agent_doc)
        if "AGENTS.md" not in agent_content:
            failures.append("AGENT.md should reference AGENTS.md.")

    return failures


def check_container_setup_docs() -> list[str]:
    failures: list[str] = []
    compose_path = ROOT / "docker-compose.yml"
    dockerfile_path = ROOT / "Dockerfile"
    readme_path = ROOT / "README.md"
    agents_path = ROOT / "AGENTS.md"

    if compose_path.exists() and not dockerfile_path.exists():
        failures.append("docker-compose.yml exists but Dockerfile is missing.")

    if compose_path.exists():
        required_command = "docker compose up --build api"
        for doc_path in (readme_path, agents_path):
            if not doc_path.exists():
                failures.append(f"Missing setup doc: {doc_path.name}.")
                continue

            doc_content = _read_text(doc_path)
            if required_command not in doc_content:
                failures.append(f"{doc_path.name} is missing container startup command: `{required_command}`.")

    return failures


def _extract_reporting_section(security_md: str) -> str:
    match = re.search(
        r"##\s+Reporting a Vulnerability(.*?)(?:\n##\s+|\Z)",
        security_md,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def check_security_policy() -> list[str]:
    failures: list[str] = []
    security_path = ROOT / "SECURITY.md"
    if not security_path.exists():
        return ["Missing SECURITY.md."]

    content = _read_text(security_path)
    normalized = " ".join(content.split())
    for marker in SECURITY_TEMPLATE_MARKERS:
        if marker in normalized:
            failures.append("SECURITY.md still contains default template placeholder text.")
            break

    lower = content.lower()
    if "## supported versions" not in lower:
        failures.append("SECURITY.md is missing '## Supported Versions'.")
    if "## reporting a vulnerability" not in lower:
        failures.append("SECURITY.md is missing '## Reporting a Vulnerability'.")

    supported_rows = [line for line in content.splitlines() if line.strip().startswith("|")]
    if len(supported_rows) < 3:
        failures.append("SECURITY.md supported versions table is missing or incomplete.")

    reporting_section = _extract_reporting_section(content)
    if not reporting_section:
        failures.append("SECURITY.md reporting section is missing content.")
    else:
        has_contact_channel = bool(
            re.search(r"https?://|security@|@[\w\-]+", reporting_section, flags=re.IGNORECASE)
        )
        if not has_contact_channel:
            failures.append("SECURITY.md reporting section does not include a contact channel.")

    return failures


def main() -> int:
    failures = [*check_agent_docs(), *check_container_setup_docs(), *check_security_policy()]
    if failures:
        print("Agent/Security docs gate FAILED:")
        for failure in failures:
            print(f" - {failure}")
        return 1

    print("Agent/Security docs gate PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
