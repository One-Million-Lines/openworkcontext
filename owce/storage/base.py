"""Abstract storage interfaces.

Three orthogonal storage concerns are kept on separate interfaces so each
can evolve independently:

* :class:`MetadataStorage` – structured records (work objects, entities ...).
* :class:`ObjectStore`     – opaque binary blobs (raw payloads, attachments).
* :class:`VectorIndex`     – embedding storage and similarity search.

A "production" deployment typically wires Postgres, S3 and pgvector
(or OpenSearch) behind these three interfaces.  Tests use the in-memory
implementations.

All filter dictionaries follow a very small convention so backends can
support them without parsing a query language:

* ``{"field": value}``        – equality
* ``{"field__in": [...]}``    – membership
* ``{"field__contains": x}``  – list/text contains
* ``{"field__gte": x}``       – greater-or-equal (numbers/timestamps)
* ``{"field__lte": x}``       – less-or-equal

Backends that cannot honour a filter MUST raise :class:`StorageError`
rather than silently returning wrong results.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Iterable, Sequence


class StorageError(RuntimeError):
    """Raised by storage backends for unrecoverable storage problems."""


class MetadataStorage(ABC):
    """Persist and query canonical work model records.

    Implementations are responsible for serialising and deserialising
    dataclass instances; the engine never touches storage internals.

    The interface is intentionally CRUD-shaped and synchronous to keep
    integration with arbitrary databases trivial. If you need async,
    wrap the calls in your own executor – do not change the interface.
    """

    # ------------------------------------------------------------ lifecycle
    @abstractmethod
    def initialize(self) -> None:
        """Create tables / collections / indexes if missing.

        Must be idempotent: calling it twice is a no-op.
        """

    @abstractmethod
    def close(self) -> None:
        """Release any underlying resources (connections, file handles)."""

    # ------------------------------------------------------------ writes
    @abstractmethod
    def upsert(self, kind: str, record: Any) -> None:
        """Insert or replace ``record`` in the collection named ``kind``.

        ``kind`` is the lowercase model class name (``"workobject"``,
        ``"entity"`` ...). The record's ``id`` is used as primary key.
        """

    @abstractmethod
    def delete(self, kind: str, record_id: str) -> None:
        """Remove a record; missing ids are a no-op."""

    # ------------------------------------------------------------ reads
    @abstractmethod
    def get(self, kind: str, record_id: str) -> Any | None:
        """Return one record by id, or ``None`` if missing."""

    @abstractmethod
    def query(
        self,
        kind: str,
        filters: dict[str, Any] | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> list[Any]:
        """Return all records matching ``filters``.

        ``order_by`` accepts ``"field"`` (asc) or ``"-field"`` (desc).
        """

    @abstractmethod
    def count(self, kind: str, filters: dict[str, Any] | None = None) -> int:
        """Cheap count, must respect the same filters as :meth:`query`."""

    # ------------------------------------------------------------ helpers
    def upsert_many(self, kind: str, records: Iterable[Any]) -> None:
        """Default implementation; backends may override for batch insert."""
        for r in records:
            self.upsert(kind, r)


class ObjectStore(ABC):
    """Opaque byte storage for raw payloads, attachments and exports."""

    @abstractmethod
    def put(self, key: str, data: bytes, content_type: str | None = None) -> None:
        """Store ``data`` under ``key``, overwriting any existing value."""

    @abstractmethod
    def get(self, key: str) -> bytes | None:
        """Return stored bytes or ``None`` if the key does not exist."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete a key; missing keys are a no-op."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return ``True`` if a value is stored under ``key``."""

    @abstractmethod
    def list_keys(self, prefix: str = "") -> list[str]:
        """Return all keys starting with ``prefix`` (lexicographically)."""


class VectorIndex(ABC):
    """Pluggable vector store for semantic search."""

    @abstractmethod
    def upsert(self, vector_id: str, embedding: Sequence[float], metadata: dict[str, Any]) -> None:
        """Insert or replace one vector."""

    @abstractmethod
    def delete(self, vector_id: str) -> None:
        """Remove one vector; missing ids are a no-op."""

    @abstractmethod
    def search(
        self,
        embedding: Sequence[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float, dict[str, Any]]]:
        """Return ``[(vector_id, score, metadata), ...]`` ranked by score (desc).

        Score semantics depend on the backend; for the built-in cosine
        index, higher is more similar (range ``[-1, 1]``).
        """
