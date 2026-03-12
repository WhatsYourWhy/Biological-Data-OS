from __future__ import annotations

from pathlib import Path

from scripts.check_validation_matrix import validate_matrix


def test_validation_matrix_guard_passes_for_repo_matrix() -> None:
    failures = validate_matrix()
    assert failures == []


def test_validation_matrix_guard_detects_unowned_unverified_rows(tmp_path: Path) -> None:
    matrix = tmp_path / "validation_matrix.md"
    matrix.write_text(
        """
| Requirement ID | Critical architecture requirement (v2/v3) | Implementation owner(s) | Verification owner(s) | Status | Notes / decision |
|---|---|---|---|---|---|
| V2-SEM-001 | semantics | app/services/semantic_resolution_service.py | tests/unit/test_semantic_state_source_truth.py | VERIFIED | ok |
| V2-LIN-001 | lineage events | TBD | tests/unit/test_lineage_controls.py | VERIFIED | ok |
| V2-LIN-002 | lineage edges | app/services/ingest_service.py | TBD | VERIFIED | ok |
| V2-RAW-001 | raw immutable | app/services/raw_store.py | tests/architecture/test_invariants.py | VERIFIED | ok |
| V2-REP-001 | replay metadata | app/services/canonicalization_service.py | tests/unit/test_lineage_replay.py | VERIFIED | ok |
| V2-RET-001 | retrieval envelope | app/services/retrieval_service.py | tests/unit/test_retrieval_service.py | VERIFIED | ok |
| V2-RET-002 | retrieval content | app/services/retrieval_service.py | tests/unit/test_retrieval_service.py | UNVERIFIED | ok |
| V3-RAW-001 | immutable raw | app/services/raw_store.py | tests/architecture/test_invariants.py | VERIFIED | ok |
| V3-DET-001 | deterministic first | app/services/semantic_resolution_service.py | tests/architecture/test_invariants.py | VERIFIED | ok |
| V3-SEM-001 | semantic separation | app/domain/semantic.py | tests/unit/test_semantic_state_source_truth.py | VERIFIED | ok |
| V3-LIN-001 | append only | app/services/lineage_service.py | tests/architecture/test_invariants.py | VERIFIED | ok |
| V3-CONF-001 | release gate | scripts/release_gate_check.py | tests/unit/test_release_gate_conformance.py | VERIFIED | ok |
""".strip(),
        encoding="utf-8",
    )

    failures = validate_matrix(matrix)

    assert "V2-LIN-001: implementation owner(s) unowned" in failures
    assert "V2-LIN-002: verification owner(s) unverified" in failures
    assert "V2-RET-002: invalid status 'UNVERIFIED'" in failures
