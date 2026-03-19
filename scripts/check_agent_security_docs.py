#!/usr/bin/env python3
"""Validate AGENT(S).md and SECURITY.md release-gate requirements."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENT_DOC_CANDIDATES = ("AGENT.md", "AGENTS.md")
SECURITY_TEMPLATE_MARKERS = (
    "Use this section to tell people about which versions of your project are currently being supported with security updates.",
    "Use this section to tell people how to report a vulnerability.",
    "Tell them where to go, how often they can expect to get an update on a reported vulnerability, what to expect if the vulnerability is accepted or declined, etc.",
)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _first_existing(paths: tuple[str, ...]) -> Path | None:
    for relative in paths:
        candidate = ROOT / relative
        if candidate.exists():
            return candidate
    return None


def check_agent_docs() -> list[str]:
    failures: list[str] = []
    agent_doc = _first_existing(AGENT_DOC_CANDIDATES)
    if agent_doc is None:
        failures.append("Missing AGENT guidance file: expected AGENT.md or AGENTS.md.")
        return failures

    content = _read_text(agent_doc).strip()
    if len(content) < 80:
        failures.append(f"{agent_doc.name} is too short to be actionable guidance.")

    lower = content.lower()
    if "cursor cloud specific instructions" not in lower and "cloud-agent" not in lower:
        failures.append(
            f"{agent_doc.name} should include cloud-agent execution guidance (e.g., Cursor Cloud instructions)."
        )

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
    failures = [*check_agent_docs(), *check_security_policy()]
    if failures:
        print("Agent/Security docs gate FAILED:")
        for failure in failures:
            print(f" - {failure}")
        return 1

    print("Agent/Security docs gate PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
