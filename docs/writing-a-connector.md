# Writing a connector

A connector has one job: turn an external system's data into
`RawEvent` instances. The rest of the pipeline is none of its business.

## The contract

```python
from owce.connectors.base import Connector
from owce.envelope import RawEvent

class MyConnector(Connector):
    name = "myservice"   # stable identifier, becomes RawEvent.source

    def fetch(self):     # required – yields RawEvent
        ...
```

That's the whole interface. `Connector` already gives you:

* `self.tenant_id`, `self.source_account_id`
* `self.cursor` – persisted incremental marker
* `self.make_event(...)` – builds a fully-populated `RawEvent`

## Recommended pattern (used by GitHub / Slack / Notion)

```python
class MyConnector(Connector):
    name = "myservice"

    def __init__(self, tenant_id, source_account_id, token, transport=None):
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.token = token
        self._transport = transport or self._default_transport

    def fetch(self):
        new_cursor = self.cursor
        for record in self._iter_records():
            yield self.make_event(
                source_object_type="thing",
                source_object_id=record["id"],
                raw_payload=record,
                operation="upserted",
                url=record.get("url"),
            )
            ts = record.get("updated_at")
            if ts and (new_cursor is None or ts > new_cursor):
                new_cursor = ts
        self.cursor = new_cursor

    def _iter_records(self):
        url = "https://api.myservice.com/things"
        while url:
            data = self._transport(url, {"Authorization": f"Bearer {self.token}"})
            yield from data["results"]
            url = data.get("next")

    @staticmethod
    def _default_transport(url, headers):
        from urllib.request import Request, urlopen
        import json
        with urlopen(Request(url, headers=headers), timeout=30) as r:
            return json.loads(r.read())
```

## Why a `transport` parameter

Every shipped connector takes a `transport=` callable so unit tests can
inject fake responses. This keeps tests fast, deterministic and
offline:

```python
def fake_transport(url, headers):
    return {"results": [{"id": "1", "updated_at": "..."}], "next": None}

c = MyConnector("t1", "a", token="x", transport=fake_transport)
events = list(c.fetch())
```

## Real-time delivery (optional)

Override `listen()` if your service pushes events (Slack Events API,
webhooks). The default ingestion loop calls `fetch()` only.

## Don't do these

* **Don't** map into the canonical model inside the connector. That's
  the normalizer's job. Connectors emit `RawEvent` with the original
  payload preserved.
* **Don't** write to source systems. OWCE is read-only by design.
* **Don't** hide secrets in source code. Accept tokens as constructor
  parameters and let callers wire them from env / secret stores.

## Testing checklist

Every shipped connector has tests covering:

1. Happy-path emission – correct `source`, `source_object_type`, `source_object_id`.
2. Pagination – follows `next_cursor` / `Link` / `?page=` correctly.
3. Cursor advance – `self.cursor` is updated to the latest timestamp.
4. Cursor filter – existing cursor is sent on the next call.
5. Auth header – present iff a token was given.
6. Error mapping – a non-OK API response surfaces as a Python exception.

Use those six tests as a template for your own.
