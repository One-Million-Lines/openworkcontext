"""Built-in :class:`ObjectStore` implementations.

For production you typically write a small adapter on top of S3, MinIO,
GCS or Azure Blob Storage. The two implementations here are enough for
local development and tests.
"""

from __future__ import annotations

import os
from pathlib import Path

from owce.storage.base import ObjectStore


class MemoryObjectStore(ObjectStore):
    """RAM-backed blob store. Useful for unit tests."""

    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}
        self._types: dict[str, str | None] = {}

    def put(self, key: str, data: bytes, content_type: str | None = None) -> None:
        """Store ``data`` under ``key`` in memory."""
        self._data[key] = bytes(data)
        self._types[key] = content_type

    def get(self, key: str) -> bytes | None:
        """Return the bytes stored under ``key`` or ``None``."""
        return self._data.get(key)

    def delete(self, key: str) -> None:
        """Remove the value stored under ``key``; missing keys are a no-op."""
        self._data.pop(key, None)
        self._types.pop(key, None)

    def exists(self, key: str) -> bool:
        """Return ``True`` if ``key`` has a value."""
        return key in self._data

    def list_keys(self, prefix: str = "") -> list[str]:
        """Return every key starting with ``prefix``, lexicographically sorted."""
        return sorted(k for k in self._data if k.startswith(prefix))


class LocalObjectStore(ObjectStore):
    """Filesystem-backed blob store.

    Keys are mapped to relative file paths under ``root``. Sub-directories
    inside a key (``"a/b/c"``) are created automatically.
    """

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        # Disallow path traversal: keys with ".." are rejected.
        if ".." in Path(key).parts:
            raise ValueError(f"Invalid object key: {key!r}")
        return self._root / key

    def put(self, key: str, data: bytes, content_type: str | None = None) -> None:
        """Write ``data`` to ``root/key``, creating parent directories."""
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get(self, key: str) -> bytes | None:
        """Read and return the bytes stored under ``key`` or ``None``."""
        path = self._path(key)
        if not path.exists():
            return None
        return path.read_bytes()

    def delete(self, key: str) -> None:
        """Delete the file stored under ``key``; missing keys are a no-op."""
        path = self._path(key)
        if path.exists():
            path.unlink()

    def exists(self, key: str) -> bool:
        """Return ``True`` if ``key`` exists on disk."""
        return self._path(key).exists()

    def list_keys(self, prefix: str = "") -> list[str]:
        """Recursively list every file under ``root`` starting with ``prefix``."""
        out: list[str] = []
        for p in self._root.rglob("*"):
            if p.is_file():
                rel = p.relative_to(self._root).as_posix()
                if rel.startswith(prefix):
                    out.append(rel)
        return sorted(out)
