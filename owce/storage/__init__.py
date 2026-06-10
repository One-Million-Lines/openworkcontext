"""Pluggable storage layer.

OWCE never talks to a database directly. All persistence goes through the
abstract base classes defined here, so users can swap an in-memory store
for SQLite, Postgres, MongoDB, a remote API, or anything else by
implementing the same interface.

Built-in backends:

* :class:`owce.storage.memory.MemoryStorage` – fast, ephemeral, ideal for
  tests and demos.
* :class:`owce.storage.sqlite.SQLiteStorage` – single-file persistent
  storage using the standard library ``sqlite3`` module.
* :class:`owce.storage.object_store.LocalObjectStore` – local filesystem
  blob store.
* :class:`owce.storage.vector.InMemoryVectorIndex` – pure-Python vector
  index (cosine similarity) for testing RAG flows without extra deps.
"""

from owce.storage.base import (
    MetadataStorage,
    ObjectStore,
    StorageError,
    VectorIndex,
)
from owce.storage.memory import MemoryStorage
from owce.storage.object_store import LocalObjectStore, MemoryObjectStore
from owce.storage.sqlite import SQLiteStorage
from owce.storage.vector import InMemoryVectorIndex

__all__ = [
    "MetadataStorage",
    "ObjectStore",
    "StorageError",
    "VectorIndex",
    "MemoryStorage",
    "SQLiteStorage",
    "LocalObjectStore",
    "MemoryObjectStore",
    "InMemoryVectorIndex",
]
