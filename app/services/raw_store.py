from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class ObjectStorage(Protocol):
    def put_object(self, key: str, data: bytes, metadata: dict[str, Any] | None = None) -> None: ...

    def get_object(self, key: str) -> bytes: ...


class InMemoryObjectStorage:
    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, dict[str, Any]]] = {}

    def put_object(self, key: str, data: bytes, metadata: dict[str, Any] | None = None) -> None:
        self._objects[key] = (data, dict(metadata or {}))

    def get_object(self, key: str) -> bytes:
        return self._objects[key][0]


class FileSystemObjectStorage:
    def __init__(self, base_path: str | Path) -> None:
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def put_object(self, key: str, data: bytes, metadata: dict[str, Any] | None = None) -> None:
        target = self.base_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def get_object(self, key: str) -> bytes:
        return (self.base_path / key).read_bytes()


class RawArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    object_key: str
    content_hash: str
    media_type: str
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class RawStoreService:
    def __init__(self, storage: ObjectStorage | None = None, *, key_prefix: str = "raw") -> None:
        self.storage = storage or InMemoryObjectStorage()
        self.key_prefix = key_prefix
        self._artifacts: dict[UUID, RawArtifact] = {}
        self._artifact_ids_by_hash: dict[str, UUID] = {}

    def store_raw_bytes(
        self,
        payload: bytes,
        *,
        media_type: str,
        source_metadata: dict[str, Any] | None = None,
    ) -> RawArtifact:
        source_metadata = dict(source_metadata or {})
        content_hash = hashlib.sha256(payload).hexdigest()
        existing_artifact_id = self._artifact_ids_by_hash.get(content_hash)
        if existing_artifact_id is not None:
            existing_artifact = self._artifacts[existing_artifact_id]
            if existing_artifact.media_type == media_type:
                return existing_artifact

        artifact = RawArtifact(
            object_key=f"{self.key_prefix}/{content_hash}",
            content_hash=content_hash,
            media_type=media_type,
            source_metadata=source_metadata,
        )
        self.storage.put_object(
            artifact.object_key,
            payload,
            metadata={"content_hash": content_hash, "media_type": media_type, **source_metadata},
        )
        self._artifacts[artifact.id] = artifact
        self._artifact_ids_by_hash[content_hash] = artifact.id
        return artifact

    def get_artifact(self, artifact_id: UUID) -> RawArtifact:
        return self._artifacts[artifact_id]

    def get_payload(self, artifact: RawArtifact) -> bytes:
        return self.storage.get_object(artifact.object_key)
