# Architecture

OWCE is built as a pipeline of **small, swappable interfaces**. Every
arrow below is an abstract base class, not a hard dependency. You can
replace any single component without touching the others.

```
External Systems
        │
        ▼
   Connectors          (one per source: GitHub, Slack, Notion, CSV, Webhook…)
        │   yields RawEvent
        ▼
   Ingestion           queue → validate → dedupe → archive raw payload
        │
        ▼
   Normalization       RawEvent → canonical records
        │
        ▼
   Enrichment          summary · entity extraction · embeddings · …
        │
        ▼
   Storage Core        MetadataStorage + ObjectStore + VectorIndex
        │
        ▼
   Context Services    SearchService · EntityService · TimelineService ·
                       MemoryService · GraphService
        │  (every read filtered by PermissionPolicy)
        ▼
   Outputs             JSON / NDJSON exporters · FastAPI · MCP server · CLI
```

## The canonical model

The whole point of OWCE is that **downstream code never sees an Email
or a Jira ticket**. It only ever sees these dataclasses:

| Type              | Use it for                                             |
| ----------------- | ------------------------------------------------------ |
| `WorkObject`      | Email, document, message, task, ticket, deal, note     |
| `Entity`          | Person, company, project, topic, product               |
| `Activity`        | "X happened at T" – sends, completes, status changes   |
| `Relationship`    | Directed link between two records (with confidence)    |
| `Collection`      | Folder, channel, workspace, repository, board          |
| `TimelineEvent`   | Meeting, deadline, milestone, status update            |
| `MemoryItem`      | Stable, extracted facts an agent should remember       |
| `Permission`      | Access-control record (private / tenant / public)      |
| `SourceReference` | Traceability back to the originating external record   |

If a new source shows up tomorrow, you map it into these — the rest of
the stack does not change.

## Why three storage interfaces?

These three concerns scale very differently:

| Interface         | Purpose                              | Typical backend       |
| ----------------- | ------------------------------------ | --------------------- |
| `MetadataStorage` | Structured records & filtered queries | Postgres / SQLite    |
| `ObjectStore`     | Raw payload bytes / large blobs      | S3 / disk             |
| `VectorIndex`     | Approximate nearest-neighbour search | pgvector / Qdrant     |

Splitting them lets you pick the cheapest tool for each job.

## Read side

The five context services are intentionally tiny:

```python
engine.search.keyword(identity, "invoice")
engine.search.semantic(identity, query_embedding, k=10)
engine.entity_view.get(identity, entity_id)
engine.timeline.for_entity(identity, entity_id, limit=50)
engine.memory.for_subject(identity, subject_id)
engine.graph.neighbors(identity, entity_id)
```

Each one applies the `PermissionPolicy` before returning data, so the
**same code** is safe to expose over HTTP, MCP, or directly inside a
process.

## What's intentionally NOT here

* No agents, no tool calling – OWCE is read-only by design.
* No specific LLM dependency.
* No write-back to source systems – that belongs in a separate layer.
* No opinionated UI – we ship JSON / NDJSON and a small HTTP layer.
