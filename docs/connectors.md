# Connectors

A **connector** is the only piece of code that knows about an external
system. It produces `RawEvent` instances; the rest of the pipeline only
ever sees those.

```python
from owce.connectors.base import Connector

class MyConnector(Connector):
    name = "mything"
    def fetch(self):
        for record in self._iter_my_thing():
            yield self.make_event(
                source_object_type="thing",
                source_object_id=record["id"],
                raw_payload=record,
                operation="upserted",
                url=record.get("url"),
            )
```

See [writing-a-connector.md](writing-a-connector.md) for the full
contract.

The package ships with five working connectors. All three real-world
ones (GitHub, Slack, Notion) use **only the Python standard library**
— no `requests`, no `httpx`, no extra install.

## CSV

`owce.connectors.CSVConnector` – import a flat file once.

```python
from owce.connectors import CSVConnector

engine.connectors.append(CSVConnector(
    tenant_id="t1",
    source_account_id="import-1",
    path="contacts.csv",
    source_object_type="contact",
    id_field="email",
))
engine.run()
```

## Webhook

`owce.connectors.WebhookConnector` – buffer events you receive from a
web handler.

```python
from owce.connectors import WebhookConnector

hook = WebhookConnector(tenant_id="t1", source_account_id="zapier")
engine.connectors.append(hook)

# inside your HTTP handler:
hook.deliver(event_id="abc", payload={"title": "Update", "content": "..."})

engine.run()
```

## GitHub Issues

`owce.connectors.github.GitHubIssuesConnector` – pull issues (and
optionally comments) from one or more repositories.

```python
from owce.connectors.github import GitHubIssuesConnector

engine.connectors.append(GitHubIssuesConnector(
    tenant_id="t1",
    source_account_id="acme-github",
    repos=["acme/api", "acme/web"],
    token=os.environ["GITHUB_TOKEN"],   # optional but recommended
    state="all",                        # "open" / "closed" / "all"
    include_comments=True,
))
```

**Auth.** Personal access token, fine-grained PAT, or GitHub App
installation token. Without a token you get the public 60 req/h limit.

**Cursor.** The connector tracks an ISO-8601 timestamp; subsequent runs
only fetch issues with `updated_at > cursor` via the GitHub `since`
parameter. Pull requests are skipped automatically.

## Slack

`owce.connectors.slack.SlackConnector` – pull channel messages (and
optionally thread replies) from one or more Slack channels.

```python
from owce.connectors.slack import SlackConnector

engine.connectors.append(SlackConnector(
    tenant_id="t1",
    source_account_id="acme-slack",
    channels=["C0123456", "C0789ABC"],   # channel IDs
    token=os.environ["SLACK_BOT_TOKEN"], # xoxb- or xoxp- token
    include_replies=True,
))
```

**Auth scopes required:**

| Scope             | Why                                    |
| ----------------- | -------------------------------------- |
| `channels:history`| Read public channel messages           |
| `channels:read`   | Resolve channel metadata               |
| `groups:history`  | Read private channels (optional)       |
| `im:history`      | Read DMs (optional)                    |
| `mpim:history`    | Read multi-person DMs (optional)       |

The bot must be **invited** into every private channel you want to ingest.

**Cursor.** A single fractional unix-epoch timestamp (Slack's `ts`).
Subsequent runs pass it as the `oldest` parameter so only newer messages
are returned.

**Rate limits.** Slack uses tier-based limits; `conversations.history`
is Tier 3 (~50 req/min). The connector paginates serially and respects
the `next_cursor` in `response_metadata`. If you ingest many channels,
schedule with a few seconds between runs.

## Notion

`owce.connectors.notion.NotionConnector` – pull every page (and
optionally every database) shared with your integration.

```python
from owce.connectors.notion import NotionConnector

engine.connectors.append(NotionConnector(
    tenant_id="t1",
    source_account_id="acme-notion",
    token=os.environ["NOTION_TOKEN"],
    include_databases=True,
))
```

**Auth.** Create an "Internal integration" in
[notion.so/my-integrations](https://www.notion.so/my-integrations),
copy the secret token, then **share each page / database** you want to
ingest with that integration (top-right `...` → *Add connections*).
Pages that aren't shared are invisible to the API.

**Cursor.** A `last_edited_time` ISO-8601 string. The connector uses the
`/v1/search` endpoint sorted by `last_edited_time` ascending; objects
older than the cursor are skipped client-side.

**Notion-Version header.** The connector pins a known-good API version
(`2022-06-28` by default). Override via the `notion_version` parameter
if you need a newer one.

## Writing your own

See [writing-a-connector.md](writing-a-connector.md). The pattern is
always: subclass `Connector`, implement `fetch()`, optionally accept a
`transport` callable so tests can run offline.
