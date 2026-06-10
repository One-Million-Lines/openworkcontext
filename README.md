# Open Work Context Engine (OWCE)

> Ingest data from many systems, normalize it into a small canonical work
> model, enrich it, store it behind pluggable backends, and expose it
> through read-only context services. No agents. No tool calling.
> No vendor lock-in.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/core%20deps-0-brightgreen)

OWCE is a small, dependency-free Python framework for building the
"context layer" your agents, assistants and BI tools read from. It does
**not** send messages, create tasks, or modify external systems. It only
collects, structures, and serves context.

---

## Why

Most knowledge / RAG products start by modelling the world around apps
(*Email*, *Calendar*, *CRM* ...). That couples you to those apps forever.
OWCE flips it: every external record is mapped to a tiny abstract model
(`WorkObject`, `Entity`, `Activity`, `Relationship`, `Collection`,
`TimelineEvent`, `MemoryItem`), and your downstream code only ever sees
that model.

Storage is fully pluggable. The core ships in-memory and SQLite
implementations and abstract base classes you implement to plug in
Postgres, pgvector, S3, OpenSearch, Neo4j, or anything else.

## Install

```bash
pip install owce                  # core, zero runtime deps
pip install 'owce[api]'           # FastAPI + uvicorn HTTP layer
pip install 'owce[postgres]'      # PostgresStorage backend (psycopg)
pip install 'owce[pgvector]'      # PgVectorIndex backend (psycopg + pgvector)
pip install 'owce[llm-openai]'    # OpenAI summarizer + embedder
pip install 'owce[mcp]'           # Read-only MCP server
pip install 'owce[test]'          # pytest for running the suite
```

## 60-second example

```python
from owce import Engine
from owce.connectors import WebhookConnector
from owce.models import Entity
from owce.permissions.policy import Identity

engine = Engine()
identity = Identity(user_id="alice", tenant_id="demo")

# Tell the engine about a project so keywords link to it.
project = Entity(tenant_id="demo", type="project", name="Odoo migration")
engine.storage.upsert("entity", project)
engine.register_entity_keywords({"odoo": project.id})

# Push events through a connector.
hook = WebhookConnector(tenant_id="demo", source_account_id="acct-1")
engine.connectors.append(hook)
hook.deliver("msg-1", {"title": "Update", "content": "Odoo migration on track."})

engine.run()  # validate, dedupe, normalize, enrich, store

for hit in engine.search.keyword(identity, "odoo"):
    print(hit.title, "::", hit.summary)
```

See [`examples/quickstart.py`](examples/quickstart.py) for the full demo.

## Architecture

```
External Systems
        ↓
   Connectors          (you implement one per source)
        ↓
   Ingestion           (queue → validate → dedupe → archive raw)
        ↓
   Normalization       (RawEvent → canonical records)
        ↓
   Enrichment          (summary, entity extraction, embeddings, ...)
        ↓
   Storage Core        (metadata + objects + vectors – all pluggable)
        ↓
   Context Services    (search, entity, timeline, memory, graph)
        ↓
   Outputs             (JSON / NDJSON exporters, optional FastAPI)
```

Each arrow is an interface, not a hard dependency. You can swap any
component without touching the others.

## Canonical model

| Type            | Use it for                                                    |
| --------------- | ------------------------------------------------------------- |
| `WorkObject`    | Email, document, message, task, ticket, deal, note, ...       |
| `Entity`        | Person, company, project, topic, product, ...                 |
| `Activity`      | "X happened at T" – sends, completes, status changes          |
| `Relationship`  | Directed link between two records (with confidence)           |
| `Collection`    | Folder, channel, workspace, repository, board                 |
| `TimelineEvent` | Meeting, deadline, milestone, status update                   |
| `MemoryItem`    | Stable, extracted facts an agent should remember              |
| `Permission`    | Access-control record (private / tenant / public + groups)    |
| `SourceReference` | Traceability back to the originating external record        |

## Pluggable storage

OWCE talks to three storage interfaces, all in
[`owce/storage/base.py`](owce/storage/base.py):

| Interface         | Built-in implementations                                |
| ----------------- | ------------------------------------------------------- |
| `MetadataStorage` | `MemoryStorage`, `SQLiteStorage`, `PostgresStorage`     |
| `ObjectStore`     | `MemoryObjectStore`, `LocalObjectStore`                 |
| `VectorIndex`     | `InMemoryVectorIndex`, `PgVectorIndex`                  |

Add S3, Qdrant, Neo4j, OpenSearch, etc. by writing small adapters that
satisfy these interfaces. Nothing else changes.

Example: a custom backend.

```python
from owce.storage.base import MetadataStorage

class MyPostgresStorage(MetadataStorage):
    def initialize(self): ...
    def close(self): ...
    def upsert(self, kind, record): ...
    def delete(self, kind, record_id): ...
    def get(self, kind, record_id): ...
    def query(self, kind, filters=None, limit=None, order_by=None): ...
    def count(self, kind, filters=None): ...

engine = Engine(storage=MyPostgresStorage(dsn="..."))
```

## Permissions

Every read goes through a `PermissionPolicy`. Three visibility levels
(`private` / `tenant` / `public`) cover the common case; subclass the
policy for richer rules.

```python
from owce.permissions.policy import Identity
ident = Identity(user_id="alice", tenant_id="acme", groups=["finance"])
results = engine.search.keyword(ident, "invoice")  # auto-filtered
```

## HTTP layer (optional)

```bash
pip install 'owce[api]'
```

```python
from owce import Engine
from owce.outputs.api import build_app

engine = Engine()
app = build_app(engine)   # FastAPI app, plug your auth middleware
```

## CLI

Installing the package adds an `owce` console script (also available as
`python -m owce`).

```bash
owce ingest --config my_config.py
owce search --config my_config.py --tenant t1 --query "odoo migration"
owce serve  --config my_config.py --host 127.0.0.1 --port 8000
```

The config file is a normal Python module that exposes a top-level
`engine = Engine(...)`.

## Connectors

* `CSVConnector` – import flat files.
* `WebhookConnector` – buffer events posted from a web handler.
* `GitHubIssuesConnector` – pull issues (and optionally comments)
  from one or more repositories.
* `SlackConnector` – pull messages (and optionally thread replies)
  from one or more channels.
* `NotionConnector` – pull pages (and optionally databases) shared
  with your integration.

All three real-world connectors (GitHub, Slack, Notion) use **only the
Python standard library** — no extra dependency. Write your own by
subclassing `owce.connectors.base.Connector` and implementing
`fetch()`. See [docs/writing-a-connector.md](docs/writing-a-connector.md).

## Enrichment

The default chain (`FirstSentenceSummarizer` + `HashingEmbedder` +
`VectorIndexWriter`) keeps the core dependency-free. Drop in real LLMs
with the OpenAI extra:

```python
from owce.enrichment.openai_llm import OpenAISummarizer, OpenAIEmbedder
from owce.enrichment.embedder import VectorIndexWriter

engine = Engine(embedder=OpenAIEmbedder())
engine.enrichment = EnrichmentPipeline([
    OpenAISummarizer(),
    VectorIndexWriter(OpenAIEmbedder(), engine.vector_index),
])
```

## MCP server (optional)

Expose the read-side services as MCP tools (`search`, `entity_view`,
`timeline`, `memory`) for Claude Desktop / Cursor / any MCP client:

```bash
pip install 'owce[mcp]'
```

```python
from owce import Engine
from owce.outputs.mcp_server import build_server

server = build_server(Engine(), allow_superuser=True)
server.run()   # stdio transport
```

## Project layout

```
owce/
  models.py            canonical dataclasses
  envelope.py          RawEvent
  engine.py            high-level facade
  cli.py / __main__.py argparse CLI (owce ingest|search|serve)
  connectors/          Connector base + CSV/Webhook/GitHub/Slack/Notion
  ingestion/           queue, validation, dedup, pipeline
  normalization/       RawEvent → canonical records
  enrichment/          summary, entity extraction, embedding (+ OpenAI)
  storage/             abstract interfaces + memory/sqlite/postgres/vector
  permissions/         policy + identity
  context/             search, entity, timeline, memory, graph services
  outputs/             exporters, optional FastAPI, optional MCP server
docs/                  guides (getting-started, architecture, connectors, ...)
index.html             single-page landing site (publish anywhere)
examples/quickstart.py
tests/                 pytest suite, 78 tests
```

## Documentation

Full guides live in [`docs/`](docs/) — see
[`docs/README.md`](docs/README.md) for the index. A single-page
project site you can publish to GitHub Pages / Netlify / anywhere is
checkedin as [`index.html`](index.html) at the repo root.

## Tests

```bash
pip install -e '.[test]'
pytest
```

## Roadmap / What's intentionally NOT here

* No agents, no tool calling – outputs are read-only by design.
* No specific LLM dependency – swap the dummy embedder/summarizer with
  your own implementation of `Enricher`.
* No Postgres / S3 / pgvector adapter shipped – everything is an
  interface so you can pick what fits.
* See [`TODO.md`](TODO.md) for follow-up tasks.

## Contributing

1. Fork, clone, `pip install -e '.[dev]'`.
2. Run `pytest -q` and `ruff check .` before opening a PR.
3. Keep the core dependency-free; new dependencies go behind extras.
4. Every new component should ship with a docstring and a test.

## License

MIT — see [`LICENSE`](LICENSE).
