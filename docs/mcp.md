# Read-only MCP server

OWCE can expose its read-side services as Model Context Protocol tools
that Claude Desktop / Cursor / any MCP client can call.

```bash
pip install 'owce[mcp]'
```

```python
from owce import Engine
from owce.outputs.mcp_server import build_server

engine = Engine()
# ... configure connectors, run ingestion, etc.

server = build_server(engine, name="owce", allow_superuser=False)
server.run()   # stdio transport
```

## Tools exposed

| Tool          | Arguments                                                   | Returns                          |
| ------------- | ----------------------------------------------------------- | -------------------------------- |
| `search`      | `tenant_id`, `user_id`, `query`, `semantic=False`, `limit=10` | List of `WorkObject` summaries  |
| `entity_view` | `tenant_id`, `user_id`, `entity_id`                         | Single entity + linked objects  |
| `timeline`    | `tenant_id`, `user_id`, `entity_id`, `limit=50`             | Chronological events            |
| `memory`      | `tenant_id`, `user_id`, `subject_id`, `limit=50`            | Stored memory items             |

Every call constructs an `Identity(user_id, tenant_id, …)` and runs the
same `PermissionPolicy` that protects the HTTP layer.

## Wiring into Claude Desktop

```json
{
  "mcpServers": {
    "owce": {
      "command": "python",
      "args": ["-m", "owce_server"],
      "env": { "OWCE_CONFIG": "/path/to/my_config.py" }
    }
  }
}
```

Where `owce_server.py` does:

```python
from owce.outputs.mcp_server import build_server
from my_config import engine
build_server(engine).run()
```
