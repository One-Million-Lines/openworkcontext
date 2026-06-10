# Getting started

OWCE is a small Python library. There is nothing to deploy. You run it
inside whatever process already has access to the systems you want to
ingest (a cron job, a worker, a notebook).

## 1. Install

```bash
pip install owce
```

That's it. Core has **zero runtime dependencies**. Every backend or
integration is an opt-in extra:

| Extra              | Adds                                          |
| ------------------ | --------------------------------------------- |
| `owce[api]`        | FastAPI + uvicorn HTTP layer                  |
| `owce[postgres]`   | `PostgresStorage` (psycopg)                   |
| `owce[pgvector]`   | `PgVectorIndex` (psycopg + pgvector)          |
| `owce[llm-openai]` | OpenAI summarizer + embedder                  |
| `owce[mcp]`        | Read-only MCP server                          |
| `owce[test]`       | pytest + pytest-cov                           |
| `owce[dev]`        | pytest + pytest-cov + ruff                    |

## 2. Your first engine

```python
from owce import Engine
from owce.connectors import WebhookConnector
from owce.models import Entity
from owce.permissions.policy import Identity

engine = Engine()                       # in-memory storage, dummy enrichers
me = Identity(user_id="alice", tenant_id="demo")

# Tell the engine about a project so keyword routing works.
project = Entity(tenant_id="demo", type="project", name="Odoo migration")
engine.storage.upsert("entity", project)
engine.register_entity_keywords({"odoo": project.id})

# Push some events through a connector.
hook = WebhookConnector(tenant_id="demo", source_account_id="acct-1")
engine.connectors.append(hook)
hook.deliver("msg-1", {"title": "Update", "content": "Odoo migration on track."})

engine.run()  # validate → dedupe → normalize → enrich → store

for hit in engine.search.keyword(me, "odoo"):
    print(hit.title, "::", hit.summary)
```

## 3. Switch to durable storage

```python
from owce import Engine
from owce.storage.sqlite import SQLiteStorage

engine = Engine(storage=SQLiteStorage("owce.db"))
```

or, for production:

```python
from owce.storage.postgres import PostgresStorage, PgVectorIndex

engine = Engine(
    storage=PostgresStorage("postgresql://owce@localhost/owce", engine.model_registry),
    vector_index=PgVectorIndex("postgresql://owce@localhost/owce", dim=1536),
)
```

## 4. Plug in a real source

```python
from owce.connectors.github import GitHubIssuesConnector

engine.connectors.append(GitHubIssuesConnector(
    tenant_id="demo",
    source_account_id="acme-github",
    repos=["acme/api", "acme/web"],
    token=os.environ["GITHUB_TOKEN"],
    include_comments=True,
))
engine.run()
```

See [connectors.md](connectors.md) for Slack, Notion, GitHub and how to
write your own.

## 5. Read it back

Everything an agent or UI needs goes through the read-side services on
`engine`:

```python
engine.search.keyword(identity, "invoice")
engine.search.semantic(identity, [0.1, 0.2, ...], k=10)
engine.entity_view.get(identity, entity_id)
engine.timeline.for_entity(identity, entity_id, limit=50)
engine.memory.for_subject(identity, subject_id)
engine.graph.neighbors(identity, entity_id)
```

Every call is filtered by the active `PermissionPolicy` – see
[permissions.md](permissions.md).
