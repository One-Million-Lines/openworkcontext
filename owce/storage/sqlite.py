"""SQLite implementation of :class:`MetadataStorage`.

Records are stored as JSON in a single table per kind. This keeps the
schema dependency-free while still giving you durable storage, ACID
guarantees and basic filtering. For high-volume production deployments
implement a Postgres backend with the same interface.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, is_dataclass
from typing import Any, Type

from owce.storage._filters import match, sort_records
from owce.storage.base import MetadataStorage, StorageError


class SQLiteStorage(MetadataStorage):
    """Single-file SQLite backend.

    Parameters
    ----------
    path:
        Path to the database file. Use ``":memory:"`` for ephemeral storage.
    model_registry:
        Optional mapping from kind name (e.g. ``"workobject"``) to the
        dataclass type. When provided, :meth:`get` and :meth:`query`
        return rehydrated instances instead of plain dicts.
    """

    def __init__(
        self,
        path: str = ":memory:",
        model_registry: dict[str, Type] | None = None,
    ) -> None:
        self._path = path
        self._conn: sqlite3.Connection | None = None
        self._models = model_registry or {}

    # lifecycle --------------------------------------------------------
    def initialize(self) -> None:
        """Open the connection and create the records table if missing."""
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS owce_records ("
            "  kind TEXT NOT NULL,"
            "  id   TEXT NOT NULL,"
            "  data TEXT NOT NULL,"
            "  PRIMARY KEY (kind, id)"
            ")"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS owce_records_kind_idx ON owce_records(kind)"
        )
        self._conn.commit()

    def close(self) -> None:
        """Close the underlying SQLite connection if open."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # writes -----------------------------------------------------------
    def upsert(self, kind: str, record: Any) -> None:
        """Insert or replace a record serialised as JSON."""
        conn = self._require_conn()
        rid, payload = self._serialise(record)
        conn.execute(
            "INSERT INTO owce_records(kind, id, data) VALUES(?, ?, ?) "
            "ON CONFLICT(kind, id) DO UPDATE SET data=excluded.data",
            (kind, rid, payload),
        )
        conn.commit()

    def delete(self, kind: str, record_id: str) -> None:
        """Delete a record by id; missing ids are a no-op."""
        conn = self._require_conn()
        conn.execute("DELETE FROM owce_records WHERE kind=? AND id=?", (kind, record_id))
        conn.commit()

    # reads ------------------------------------------------------------
    def get(self, kind: str, record_id: str) -> Any | None:
        """Fetch one record by id and rehydrate it if a model is registered."""
        conn = self._require_conn()
        row = conn.execute(
            "SELECT data FROM owce_records WHERE kind=? AND id=?",
            (kind, record_id),
        ).fetchone()
        if not row:
            return None
        return self._deserialise(kind, row[0])

    def query(
        self,
        kind: str,
        filters: dict[str, Any] | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> list[Any]:
        """Load every record of ``kind`` then filter / sort / limit in Python."""
        conn = self._require_conn()
        rows = conn.execute(
            "SELECT data FROM owce_records WHERE kind=?", (kind,)
        ).fetchall()
        records = [self._deserialise(kind, r[0]) for r in rows]
        records = [r for r in records if match(r, filters)]
        records = sort_records(records, order_by)
        if limit is not None:
            records = records[:limit]
        return records

    def count(self, kind: str, filters: dict[str, Any] | None = None) -> int:
        """Cheap count without filters; falls back to a Python pass otherwise."""
        if not filters:
            conn = self._require_conn()
            row = conn.execute(
                "SELECT COUNT(*) FROM owce_records WHERE kind=?", (kind,)
            ).fetchone()
            return int(row[0])
        return len(self.query(kind, filters=filters))

    # internals --------------------------------------------------------
    def _require_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise StorageError("SQLiteStorage.initialize() must be called before use.")
        return self._conn

    @staticmethod
    def _serialise(record: Any) -> tuple[str, str]:
        if is_dataclass(record):
            d = asdict(record)
        elif isinstance(record, dict):
            d = record
        else:
            raise TypeError(f"Cannot store record of type {type(record)!r}")
        rid = d.get("id")
        if not rid:
            raise ValueError("Record is missing an 'id' field.")
        return rid, json.dumps(d, default=str)

    def _deserialise(self, kind: str, payload: str) -> Any:
        data = json.loads(payload)
        model = self._models.get(kind)
        if model is None:
            return data
        # Be lenient: ignore unknown extra fields rather than crashing.
        valid_fields = {f for f in model.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in data.items() if k in valid_fields}
        return model(**clean)
