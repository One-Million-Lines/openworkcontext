# OWCE – Follow-up Tasks

The MVP is intentionally minimal: zero runtime dependencies, in-memory
and SQLite storage, deterministic toy enrichers, read-only services and
58 passing tests at 94% coverage. This file collects everything I (or
the next contributor) might want to do next, grouped by impact.

## High value, low effort

- [x] **Postgres backend** for `MetadataStorage` using `psycopg` (extra:
  `owce[postgres]`). Mirror the JSONB pattern of `SQLiteStorage` so the
  schema stays one table.
- [ ] **S3 / MinIO `ObjectStore`** using `boto3` (extra: `owce[s3]`).
- [x] **pgvector `VectorIndex`** (extra: `owce[pgvector]`).
- [x] **CLI** (`python -m owce`) with sub-commands `ingest`, `search`,
  `export`, `serve`.
- [ ] **Structured logging config** helper so users get JSON logs in one
  call.

## Real-world connectors

- [ ] Generic **REST API** connector with pluggable auth + cursor.
- [ ] **Google Workspace** (Gmail + Drive + Calendar) starter.
- [ ] **Microsoft Graph** starter.
- [x] **Slack** events connector (Web API).
- [x] **Notion** connector.
- [ ] **Linear**, **Jira** starters.
- [x] **GitHub Issues** connector (stdlib-only, no extra dep).
- [ ] Document each connector's required scopes and rate-limit handling.

## Enrichment

- [x] Optional **LLM summarizer + embedder** (`owce[llm-openai]`)
  implementing the same `Enricher` interface.
- [ ] Optional **sentence-transformers embedder** (`owce[embeddings]`).
- [ ] **Relationship extractor** that turns entity co-occurrence into
  `Relationship` records with confidence scores.
- [ ] **Importance / freshness scorer** that writes back to
  `WorkObject.metadata`.

## Storage hardening

- [ ] Add a **batch upsert** path to the SQLite backend (single
  transaction for `upsert_many`).
- [ ] Add **migrations** for schema changes (Alembic in the Postgres
  adapter).
- [ ] Support **soft delete** + tombstones so connectors that send
  delete events do not lose history.

## Permissions

- [ ] **Group resolver** interface so `Identity.groups` can be computed
  on the fly (LDAP / IdP / Slack workspace membership).
- [ ] **Audit log writer** so every permission decision can be persisted.

## Ingestion

- [ ] **Redis-backed `Queue`** implementation for multi-worker setups.
- [ ] Persistent **sync cursor** storage (today the connector just owns
  its own `cursor` attribute).
- [ ] **Retry / dead-letter** support in the pipeline.

## Outputs

- [ ] **Webhook output** that POSTs new/updated records to a URL.
- [ ] **Parquet exporter** (extra: `owce[parquet]`).
- [x] **Read-only MCP server** wrapper on top of the existing context
  services (`owce[mcp]`).

## Tests / quality

- [ ] Property-based tests with **Hypothesis** for the storage filter
  evaluator.
- [ ] Contract tests so any new `MetadataStorage` / `ObjectStore` /
  `VectorIndex` implementation can be validated by inheriting one base
  test class.
- [x] CI: GitHub Actions running `pytest` and `ruff` on Python 3.10/11/12.

## Documentation

- [ ] `docs/` site (MkDocs Material) with architecture, recipes, and an
  API reference generated from docstrings.
- [ ] "Build your own connector" tutorial.
- [ ] "Replace SQLite with Postgres" how-to.
- [ ] Architecture decision records (ADRs) for the choices made in the
  MVP (no pydantic, sync pipeline, JSONB storage, ...).

## Nice-to-have

- [ ] Web UI (React + the FastAPI layer) for browsing entities,
  timelines and search results.
- [ ] Pluggable **identity providers** (OIDC / SAML helpers).
- [ ] **Multi-tenant admin** endpoints (list connectors, last sync
  time, error counts).
