# Storage

OWCE talks to three storage interfaces, all defined in
[`owce/storage/base.py`](../owce/storage/base.py). You pick one
implementation per interface, pass them to `Engine(...)`, and the rest
of the pipeline doesn't care.

| Interface         | Purpose                                | Built-in implementations                              |
| ----------------- | -------------------------------------- | ----------------------------------------------------- |
| `MetadataStorage` | Structured records & filtered queries  | `MemoryStorage`, `SQLiteStorage`, `PostgresStorage`   |
| `ObjectStore`     | Raw payload bytes / large blobs        | `MemoryObjectStore`, `LocalObjectStore`               |
| `VectorIndex`     | Approximate nearest-neighbour search   | `InMemoryVectorIndex`, `PgVectorIndex`                |

## In-memory (default)

```python
from owce import Engine
engine = Engine()   # MemoryStorage + MemoryObjectStore + InMemoryVectorIndex
```

Use for tests, demos, notebooks.

## SQLite

```python
from owce import Engine
from owce.storage.sqlite import SQLiteStorage

engine = Engine(storage=SQLiteStorage("owce.db"))
```

Single file, zero deps. Good for single-machine deployments up to a few
million records.

## Postgres

```bash
pip install 'owce[postgres]'
```

```python
from owce import Engine
from owce.storage.postgres import PostgresStorage

engine = Engine()
engine.storage = PostgresStorage(
    dsn="postgresql://owce@localhost/owce",
    model_registry=engine.model_registry,
)
engine.storage.initialize()
```

Stores every record kind in a **single JSONB table** (one row per
record, kind as a column) so schema migrations stay trivial. Indices on
`tenant_id`, `kind`, `id` are created automatically.

## pgvector

```bash
pip install 'owce[pgvector]'
```

```python
from owce.storage.postgres import PgVectorIndex

engine.vector_index = PgVectorIndex(
    dsn="postgresql://owce@localhost/owce",
    dim=1536,
)
engine.vector_index.initialize()   # CREATE EXTENSION IF NOT EXISTS vector
```

Uses cosine distance (`<=>`) and stores vectors in a dedicated
`owce_vectors` table.

## Writing your own backend

Subclass the interface and pass it to the engine. Nothing else changes:

```python
from owce.storage.base import MetadataStorage

class MyMongoStorage(MetadataStorage):
    def initialize(self): ...
    def close(self): ...
    def upsert(self, kind, record): ...
    def delete(self, kind, record_id): ...
    def get(self, kind, record_id): ...
    def query(self, kind, filters=None, limit=None, order_by=None): ...
    def count(self, kind, filters=None): ...

engine = Engine(storage=MyMongoStorage(uri="..."))
```

The `query` filter format is the small dict-of-dicts evaluator
documented in `owce.storage.filters`. The `MemoryStorage` and
`SQLiteStorage` implementations are both <200 lines each and serve as
good reference templates.
