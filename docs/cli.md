# Command-line interface

Installing the package adds an `owce` console script (also runnable as
`python -m owce`).

```bash
owce --help
owce ingest --config my_config.py
owce search --config my_config.py --tenant t1 --query "odoo migration"
owce serve  --config my_config.py --host 127.0.0.1 --port 8000
```

## The config file

The `--config` argument points to a plain Python file that exposes a
top-level `engine` attribute. Everything else (connectors, storage,
enrichment) is up to you.

```python
# my_config.py
import os
from owce import Engine
from owce.storage.sqlite import SQLiteStorage
from owce.connectors.github import GitHubIssuesConnector
from owce.connectors.slack import SlackConnector
from owce.connectors.notion import NotionConnector

engine = Engine(storage=SQLiteStorage("owce.db"))
engine.connectors.extend([
    GitHubIssuesConnector(
        tenant_id="t1", source_account_id="acme",
        repos=["acme/api"], token=os.environ["GITHUB_TOKEN"],
    ),
    SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=["C0123456"], token=os.environ["SLACK_BOT_TOKEN"],
    ),
    NotionConnector(
        tenant_id="t1", source_account_id="acme",
        token=os.environ["NOTION_TOKEN"],
    ),
])
```

Now:

```bash
owce ingest --config my_config.py
owce search --config my_config.py --tenant t1 --query "ship date"
```

## `serve`

Boots the FastAPI HTTP layer (requires `pip install 'owce[api]'`).
Plug your own auth middleware in front; the bundled app ships without
one on purpose.
