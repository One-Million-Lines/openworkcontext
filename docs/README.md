# OWCE documentation

Practical, copy-pasteable docs for the Open Work Context Engine.

| Guide                                              | When to read it                            |
| -------------------------------------------------- | ------------------------------------------ |
| [getting-started.md](getting-started.md)           | Install, first engine, first search.       |
| [architecture.md](architecture.md)                 | Mental model of the pipeline and the canonical types. |
| [connectors.md](connectors.md)                     | Built-in connectors (CSV, Webhook, GitHub, Slack, Notion). |
| [writing-a-connector.md](writing-a-connector.md)   | The 6-step pattern every connector follows. |
| [storage.md](storage.md)                           | Memory / SQLite / Postgres + pgvector.     |
| [enrichment.md](enrichment.md)                     | Default chain and how to plug in OpenAI.   |
| [permissions.md](permissions.md)                   | The `Identity` + `PermissionPolicy` model. |
| [cli.md](cli.md)                                   | `owce ingest / search / serve`.            |
| [mcp.md](mcp.md)                                   | Read-only MCP server for Claude / Cursor.  |

If anything in here is wrong or unclear, open an issue.
