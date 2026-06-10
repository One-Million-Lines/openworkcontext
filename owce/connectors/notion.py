"""Notion connector.

Pulls pages and (optionally) databases from a Notion workspace via the
official Notion REST API. Uses only the standard library (``urllib``)
so no extra runtime dependency is required.

Authentication
--------------
Requires a Notion integration token (``ntn_...`` or ``secret_...``) with
the integration explicitly shared on the pages / databases you want to
ingest. The connector sends ``Authorization: Bearer <token>`` and the
required ``Notion-Version`` header.

Example
-------
::

    from owce.connectors.notion import NotionConnector

    notion = NotionConnector(
        tenant_id="t1",
        source_account_id="acme-notion",
        token=os.environ["NOTION_TOKEN"],
        include_databases=True,
    )
    engine.add_connector(notion)
    engine.run()

Cursor
------
The connector tracks the maximum ``last_edited_time`` seen across all
objects. Subsequent runs use the ``search`` endpoint sorted by
``last_edited_time`` ascending and stop paginating once an object older
than the cursor is encountered.
"""

from __future__ import annotations

import json
from typing import Iterable, Iterator
from urllib.request import Request, urlopen

from owce.connectors.base import Connector
from owce.envelope import RawEvent

_API = "https://api.notion.com/v1"
_NOTION_VERSION = "2022-06-28"


class NotionConnector(Connector):
    """Connector that pulls Notion pages incrementally.

    Parameters
    ----------
    tenant_id, source_account_id:
        Standard connector identity.
    token:
        Notion integration token (bearer).
    include_databases:
        If ``True``, also emit database objects (``source_object_type``
        ``"database"``) in addition to pages.
    page_size:
        Page size for ``/v1/search`` (max 100, default 100).
    notion_version:
        Value of the ``Notion-Version`` header; defaults to a known-good
        stable release.
    transport:
        Override for testing. Callable ``(method, url, headers, body)
        -> dict`` performing the HTTP request and returning parsed JSON.
    """

    name = "notion"

    def __init__(
        self,
        tenant_id: str,
        source_account_id: str,
        token: str,
        include_databases: bool = False,
        page_size: int = 100,
        notion_version: str = _NOTION_VERSION,
        transport=None,
    ) -> None:
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.token = token
        self.include_databases = include_databases
        self.page_size = max(1, min(int(page_size), 100))
        self.notion_version = notion_version
        self._transport = transport or self._default_transport

    # ----------------------------------------------------------- fetch
    def fetch(self) -> Iterable[RawEvent]:
        """Yield Notion page (and optional database) events."""
        new_cursor = self.cursor
        for obj in self._iter_objects():
            kind = obj.get("object")
            if kind == "page":
                stype = "page"
            elif kind == "database" and self.include_databases:
                stype = "database"
            else:
                continue
            last_edited = obj.get("last_edited_time")
            if self.cursor and last_edited and last_edited <= self.cursor:
                continue
            yield self.make_event(
                source_object_type=stype,
                source_object_id=obj["id"],
                raw_payload=obj,
                operation="upserted",
                url=obj.get("url"),
            )
            if last_edited and (new_cursor is None or last_edited > new_cursor):
                new_cursor = last_edited
        self.cursor = new_cursor

    # --------------------------------------------------------- iterators
    def _iter_objects(self) -> Iterator[dict]:
        start_cursor: str | None = None
        while True:
            body: dict = {
                "page_size": self.page_size,
                "sort": {
                    "direction": "ascending",
                    "timestamp": "last_edited_time",
                },
            }
            if start_cursor:
                body["start_cursor"] = start_cursor
            data = self._transport(
                "POST", f"{_API}/search", self._headers(), body,
            )
            for item in data.get("results", []):
                yield item
            if not data.get("has_more"):
                return
            start_cursor = data.get("next_cursor")
            if not start_cursor:
                return

    # --------------------------------------------------------- transport
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Notion-Version": self.notion_version,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "owce-notion-connector",
        }

    @staticmethod
    def _default_transport(
        method: str, url: str, headers: dict[str, str], body: dict | None,
    ):
        data = json.dumps(body or {}).encode("utf-8")
        req = Request(url, data=data, headers=headers, method=method)
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
