"""Slack connector.

Pulls messages (and optionally thread replies) from one or more Slack
channels via the public Web API. Uses only the standard library
(``urllib``) so no extra runtime dependency is required.

Authentication
--------------
A Slack bot or user token is required. The token must have at least:

* ``channels:history`` and ``channels:read`` for public channels, plus
* ``groups:history`` for private channels,
* ``im:history`` / ``mpim:history`` for direct / multi-person messages.

Example
-------
::

    from owce.connectors.slack import SlackConnector

    slack = SlackConnector(
        tenant_id="t1",
        source_account_id="acme-workspace",
        channels=["C0123456", "C0789ABC"],
        token=os.environ["SLACK_BOT_TOKEN"],
        include_replies=True,
    )
    engine.add_connector(slack)
    engine.run()

Cursor
------
The connector tracks a single ``oldest`` timestamp across all channels
(the maximum ``ts`` of any message seen). Subsequent runs only fetch
messages with ``ts`` strictly greater than the cursor.
"""

from __future__ import annotations

import json
from typing import Iterable, Iterator
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from owce.connectors.base import Connector
from owce.envelope import RawEvent

_API = "https://slack.com/api"


class SlackConnector(Connector):
    """Connector that pulls Slack channel messages incrementally.

    Parameters
    ----------
    tenant_id, source_account_id:
        Standard connector identity. ``source_account_id`` is typically
        the Slack workspace / team identifier.
    channels:
        Iterable of channel IDs (``C...``, ``G...``, ``D...``).
    token:
        Slack bearer token (``xoxb-...`` for bots, ``xoxp-...`` for users).
    include_replies:
        If ``True``, fetch every parent message's thread replies and
        emit them as ``source_object_type="reply"``.
    page_limit:
        Page size for ``conversations.history`` / ``conversations.replies``
        (max 1000, default 200).
    transport:
        Override for testing. Callable ``(url, headers) -> dict`` that
        performs the HTTP GET and returns the parsed JSON body.
    """

    name = "slack"

    def __init__(
        self,
        tenant_id: str,
        source_account_id: str,
        channels: Iterable[str],
        token: str,
        include_replies: bool = False,
        page_limit: int = 200,
        transport=None,
    ) -> None:
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.channels = list(channels)
        self.token = token
        self.include_replies = include_replies
        self.page_limit = max(1, min(int(page_limit), 1000))
        self._transport = transport or self._default_transport

    # ----------------------------------------------------------- fetch
    def fetch(self) -> Iterable[RawEvent]:
        """Yield message (and optional reply) events for every configured channel."""
        new_cursor = self.cursor
        for channel in self.channels:
            for msg in self._iter_history(channel):
                ts = msg.get("ts")
                if not ts:
                    continue
                yield self.make_event(
                    source_object_type="message",
                    source_object_id=f"{channel}:{ts}",
                    raw_payload={**msg, "_channel": channel},
                    operation="upserted",
                )
                if new_cursor is None or ts > new_cursor:
                    new_cursor = ts
                if (
                    self.include_replies
                    and msg.get("thread_ts") == ts
                    and int(msg.get("reply_count", 0)) > 0
                ):
                    for reply in self._iter_replies(channel, ts):
                        if reply.get("ts") == ts:
                            continue  # parent is returned first; skip dup
                        rts = reply.get("ts")
                        if not rts:
                            continue
                        yield self.make_event(
                            source_object_type="reply",
                            source_object_id=f"{channel}:{ts}:{rts}",
                            raw_payload={
                                **reply, "_channel": channel, "_thread_ts": ts,
                            },
                            operation="upserted",
                        )
                        if new_cursor is None or rts > new_cursor:
                            new_cursor = rts
        self.cursor = new_cursor

    # --------------------------------------------------------- iterators
    def _iter_history(self, channel: str) -> Iterator[dict]:
        cursor: str | None = None
        while True:
            params: dict[str, str] = {
                "channel": channel,
                "limit": str(self.page_limit),
            }
            if self.cursor:
                # Slack uses fractional unix-epoch timestamps as strings.
                params["oldest"] = self.cursor
            if cursor:
                params["cursor"] = cursor
            url = f"{_API}/conversations.history?{urlencode(params)}"
            data = self._call(url)
            for m in data.get("messages", []):
                yield m
            cursor = (data.get("response_metadata") or {}).get("next_cursor") or ""
            if not cursor:
                return

    def _iter_replies(self, channel: str, ts: str) -> Iterator[dict]:
        cursor: str | None = None
        while True:
            params = {"channel": channel, "ts": ts, "limit": str(self.page_limit)}
            if cursor:
                params["cursor"] = cursor
            url = f"{_API}/conversations.replies?{urlencode(params)}"
            data = self._call(url)
            for m in data.get("messages", []):
                yield m
            cursor = (data.get("response_metadata") or {}).get("next_cursor") or ""
            if not cursor:
                return

    # --------------------------------------------------------- transport
    def _call(self, url: str) -> dict:
        data = self._transport(url, self._headers())
        if not data.get("ok", False):
            raise RuntimeError(f"Slack API error: {data.get('error', 'unknown')}")
        return data

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "owce-slack-connector",
        }

    @staticmethod
    def _default_transport(url: str, headers: dict[str, str]):
        req = Request(url, headers=headers)
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
