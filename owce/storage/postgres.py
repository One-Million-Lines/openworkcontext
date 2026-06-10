"""Postgres implementations of :class:`MetadataStorage` and :class:`VectorIndex`.

These backends are intentionally thin wrappers over a single JSONB table
per concern. They mirror the SQLite backend's schema philosophy so
switching between the two during development is friction-free.

Dependencies (install with ``pip install 'owce[postgres]'`` and/or
``pip install 'owce[pgvector]'``):

* ``psycopg`` (v3) – used by :class:`PostgresStorage`.
* ``psycopg`` plus the ``pgvector`` extension installed in the target
  database – used by :class:`PgVectorIndex`.

The vector backend executes ``CREATE EXTENSION IF NOT EXISTS vector`` on
initialisation so the calling role needs the matching privilege.
"""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from typing import Any, Sequence, Type

from owce.storage._filters import match, sort_records
from owce.storage.base import MetadataStorage, StorageError, VectorIndex


def _require_psycopg():
    try:
        import psycopg  # type: ignore
    except ImportError as exc:  # pragma: no cover - import guard
        raise StorageError(
            "psycopg is required for the Postgres backends. "
            "Install with: pip install 'owce[postgres]'"
        ) from exc
    return psycopg


class PostgresStorage(MetadataStorage):
    """Postgres-backed metadata storage using a single JSONB table.

    Parameters
    ----------
    dsn:
        libpq connection string (``postgresql://user:pass@host:5432/db``).
    model_registry:
        Optional mapping from kind name to dataclass type; when provided
        :meth:`get` and :meth:`query` return rehydrated instances.
    table:
        Override the default ``owce_records`` table name (useful for
        multi-tenant deployments using one database per environment).
    """

    def __init__(
        self,
        dsn: str,
        model_registry: dict[str, Type] | None = None,
        table: str = "owce_records",
    ) -> None:
        self._dsn = dsn
        self._models = model_registry or {}
        self._table = table
        self._conn = None  # type: ignore[assignment]

    # lifecycle --------------------------------------------------------
    def initialize(self) -> None:
        """Open the connection and create the records table if missing."""
        psycopg = _require_psycopg()
        self._conn = psycopg.connect(self._dsn, autocommit=True)
        with self._conn.cursor() as cur:
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS {self._table} ("
                "  kind TEXT NOT NULL,"
                "  id   TEXT NOT NULL,"
                "  data JSONB NOT NULL,"
                "  PRIMARY KEY (kind, id)"
                ")"
            )
            cur.execute(
                f"CREATE INDEX IF NOT EXISTS {self._table}_kind_idx "
                f"ON {self._table}(kind)"
            )

    def close(self) -> None:
        """Close the underlying connection if open."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # writes -----------------------------------------------------------
    def upsert(self, kind: str, record: Any) -> None:
        """Insert or replace a record serialised as JSONB."""
        conn = self._require_conn()
        rid, payload = self._serialise(record)
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {self._table}(kind, id, data) VALUES(%s, %s, %s::jsonb) "
                f"ON CONFLICT (kind, id) DO UPDATE SET data=EXCLUDED.data",
                (kind, rid, payload),
            )

    def delete(self, kind: str, record_id: str) -> None:
        """Delete a record by id; missing ids are a no-op."""
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(
                f"DELETE FROM {self._table} WHERE kind=%s AND id=%s",
                (kind, record_id),
            )

    # reads ------------------------------------------------------------
    def get(self, kind: str, record_id: str) -> Any | None:
        """Fetch one record by id and rehydrate if a model is registered."""
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT data FROM {self._table} WHERE kind=%s AND id=%s",
                (kind, record_id),
            )
            row = cur.fetchone()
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
        """Load all records of ``kind`` then filter / sort / limit in Python.

        The Python-side evaluator keeps the storage backend identical to
        :class:`SQLiteStorage`. Translate filters to SQL in your own
        subclass if you need pushdown for very large tables.
        """
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(f"SELECT data FROM {self._table} WHERE kind=%s", (kind,))
            rows = cur.fetchall()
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
            with conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) FROM {self._table} WHERE kind=%s", (kind,))
                row = cur.fetchone()
            return int(row[0])
        return len(self.query(kind, filters=filters))

    # internals --------------------------------------------------------
    def _require_conn(self):
        if self._conn is None:
            raise StorageError("PostgresStorage.initialize() must be called before use.")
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

    def _deserialise(self, kind: str, payload: Any) -> Any:
        data = payload if isinstance(payload, dict) else json.loads(payload)
        model = self._models.get(kind)
        if model is None:
            return data
        valid = {f for f in model.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in data.items() if k in valid}
        return model(**clean)


class PgVectorIndex(VectorIndex):
    """pgvector-backed :class:`VectorIndex`.

    Stores ``(vector_id, embedding, metadata)`` rows in a single table.
    The ``embedding`` column uses the ``vector`` type from the pgvector
    extension. Cosine distance (``<=>``) is used to rank results.

    Parameters
    ----------
    dsn:
        libpq connection string.
    dim:
        Dimension of the embeddings. Must match the embedder.
    table:
        Override the default ``owce_vectors`` table name.
    """

    def __init__(
        self,
        dsn: str,
        dim: int,
        table: str = "owce_vectors",
    ) -> None:
        self._dsn = dsn
        self._dim = int(dim)
        self._table = table
        self._conn = None  # type: ignore[assignment]

    # lifecycle --------------------------------------------------------
    def initialize(self) -> None:
        """Open the connection, ensure the extension exists and create the table."""
        psycopg = _require_psycopg()
        self._conn = psycopg.connect(self._dsn, autocommit=True)
        with self._conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS {self._table} ("
                "  id TEXT PRIMARY KEY,"
                f"  embedding vector({self._dim}) NOT NULL,"
                "  metadata JSONB NOT NULL DEFAULT '{}'::jsonb"
                ")"
            )

    def close(self) -> None:
        """Close the connection if open."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # writes -----------------------------------------------------------
    def upsert(self, vector_id: str, embedding: Sequence[float], metadata: dict[str, Any]) -> None:
        """Insert or replace one vector and its metadata."""
        conn = self._require_conn()
        if len(embedding) != self._dim:
            raise ValueError(
                f"Embedding dim {len(embedding)} does not match index dim {self._dim}."
            )
        literal = "[" + ",".join(repr(float(x)) for x in embedding) + "]"
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {self._table}(id, embedding, metadata) "
                f"VALUES(%s, %s::vector, %s::jsonb) "
                f"ON CONFLICT (id) DO UPDATE SET "
                f"  embedding=EXCLUDED.embedding, metadata=EXCLUDED.metadata",
                (vector_id, literal, json.dumps(metadata or {})),
            )

    def delete(self, vector_id: str) -> None:
        """Remove one vector; missing ids are a no-op."""
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {self._table} WHERE id=%s", (vector_id,))

    def search(
        self,
        embedding: Sequence[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float, dict[str, Any]]]:
        """Return the ``top_k`` most similar vectors after applying filters.

        Filters are evaluated in Python over the result page, so use
        equality filters with low cardinality. Over-fetch by ``top_k*4``
        to compensate when filters discard rows.
        """
        conn = self._require_conn()
        if len(embedding) != self._dim:
            raise ValueError(
                f"Query dim {len(embedding)} does not match index dim {self._dim}."
            )
        literal = "[" + ",".join(repr(float(x)) for x in embedding) + "]"
        page = max(top_k * 4, top_k)
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT id, metadata, 1 - (embedding <=> %s::vector) AS score "
                f"FROM {self._table} ORDER BY embedding <=> %s::vector LIMIT %s",
                (literal, literal, page),
            )
            rows = cur.fetchall()
        results: list[tuple[str, float, dict[str, Any]]] = []
        for vid, meta, score in rows:
            meta = meta or {}
            if filters and not all(meta.get(k) == v for k, v in filters.items()):
                continue
            results.append((vid, float(score), dict(meta)))
            if len(results) >= top_k:
                break
        return results

    # internals --------------------------------------------------------
    def _require_conn(self):
        if self._conn is None:
            raise StorageError("PgVectorIndex.initialize() must be called before use.")
        return self._conn
