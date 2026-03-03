from __future__ import annotations

import hashlib
from typing import Any

from app.domain.enums import SemanticState
from app.domain.lineage import LineageEvent
from app.domain.semantic import SemanticAssertion
from app.services.raw_store import RawArtifact, RawStoreService


def assert_raw_artifact_immutable(
    *,
    store: RawStoreService,
    artifact: RawArtifact,
    expected_payload: bytes,
    media_type: str,
) -> None:
    """Assert raw artifacts remain immutable once persisted."""
    stored_payload = store.get_payload(artifact)
    expected_hash = hashlib.sha256(expected_payload).hexdigest()

    assert stored_payload == expected_payload
    assert artifact.content_hash == expected_hash

    duplicate = store.store_raw_bytes(expected_payload, media_type=media_type)
    assert duplicate.id == artifact.id
    assert store.get_payload(duplicate) == expected_payload


def assert_deterministic_precedes_probabilistic(execution_trace: list[str]) -> None:
    """Assert deterministic mapping runs before probabilistic ranking."""
    deterministic_idx = execution_trace.index("deterministic")
    probabilistic_idx = execution_trace.index("probabilistic")
    assert deterministic_idx < probabilistic_idx


def assert_semantic_state_separation(assertion: SemanticAssertion) -> None:
    """Assert asserted/canonicalized/inferred fields do not collapse together."""
    assert assertion.asserted_value is not None

    if assertion.state == SemanticState.CANONICALIZED:
        assert assertion.canonicalized_value is not None
        assert assertion.inferred_value is None
    elif assertion.state == SemanticState.INFERRED:
        assert assertion.inferred_value is not None
        assert assertion.canonicalized_value is None


def assert_lineage_append_only(
    before_events: list[LineageEvent],
    after_events: list[LineageEvent],
) -> None:
    """Assert lineage history can only be extended, never rewritten."""
    assert len(after_events) >= len(before_events)
    assert after_events[: len(before_events)] == before_events
