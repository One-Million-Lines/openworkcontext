"""In-memory implementation of :class:`MetadataStorage`.

Use for tests, demos, and small batch jobs. Data is lost on process exit.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, is_dataclass
from typing import Any

from owce.storage._filters import match, sort_records
from owce.storage.base import MetadataStorage


class MemoryStorage(MetadataStorage):
    """Thread-unsafe in-process storage backed by plain ``dict`` objects."""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, Any]] = {}

    # lifecycle --------------------------------------------------------
    def initialize(self) -> None:  # noqa: D401 - interface
        """No-op; collections are created lazily on first write."""
        return None

    def close(self) -> None:
        """Drop all stored data."""
        self._data.clear()

    # writes -----------------------------------------------------------
    def upsert(self, kind: str, record: Any) -> None:
        """Insert or replace ``record`` in the in-memory bucket ``kind``."""
        bucket = self._data.setdefault(kind, {})
        rid = self._record_id(record)
        bucket[rid] = copy.deepcopy(record)

    def delete(self, kind: str, record_id: str) -> None:
        """Remove a record by id; missing ids are a no-op."""
        self._data.get(kind, {}).pop(record_id, None)

    # reads ------------------------------------------------------------
    def get(self, kind: str, record_id: str) -> Any | None:
        """Return a deep copy of the stored record, or ``None``."""
        rec = self._data.get(kind, {}).get(record_id)
        return copy.deepcopy(rec) if rec is not None else None

    def query(
        self,
        kind: str,
        filters: dict[str, Any] | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> list[Any]:
        """Return all matching records (deep-copied) with optional ordering."""
        records = [copy.deepcopy(r) for r in self._data.get(kind, {}).values() if match(r, filters)]
        records = sort_records(records, order_by)
        if limit is not None:
            records = records[:limit]
        return records

    def count(self, kind: str, filters: dict[str, Any] | None = None) -> int:
        """Count matching records without materialising the result list."""
        return sum(1 for r in self._data.get(kind, {}).values() if match(r, filters))

    # helpers ----------------------------------------------------------
    @staticmethod
    def _record_id(record: Any) -> str:
        if is_dataclass(record):
            d = asdict(record)
        elif isinstance(record, dict):
            d = record
        else:
            raise TypeError(f"Cannot store record of type {type(record)!r}")
        rid = d.get("id")
        if not rid:
            raise ValueError("Record is missing an 'id' field.")
        return rid
