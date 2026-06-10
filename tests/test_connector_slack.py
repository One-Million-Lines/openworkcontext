"""Unit tests for the Slack connector (no network)."""

from __future__ import annotations

import pytest

from owce.connectors.slack import SlackConnector


def _make_transport(responses: dict[str, list[dict]]):
    """Serve queued responses keyed by URL substring.

    Each value is a list of successive responses; the first is popped
    on each matching call. If the queue is empty, an empty ``ok`` body
    is returned so pagination terminates cleanly.
    """
    calls: list[tuple[str, dict]] = []

    def transport(url: str, headers: dict):
        calls.append((url, headers))
        for key in sorted(responses.keys(), key=len, reverse=True):
            if key in url and responses[key]:
                return responses[key].pop(0)
        return {"ok": True, "messages": [], "response_metadata": {"next_cursor": ""}}

    transport.calls = calls  # type: ignore[attr-defined]
    return transport


def test_emits_message_events():
    transport = _make_transport({
        "conversations.history": [
            {
                "ok": True,
                "messages": [
                    {"ts": "1700000000.000100", "text": "hello", "user": "U1"},
                    {"ts": "1700000100.000200", "text": "world", "user": "U2"},
                ],
                "response_metadata": {"next_cursor": ""},
            },
        ],
    })
    slack = SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=["C123"], token="xoxb-secret", transport=transport,
    )
    events = list(slack.fetch())
    assert [e.source_object_type for e in events] == ["message", "message"]
    assert events[0].source == "slack"
    assert events[0].source_object_id == "C123:1700000000.000100"
    assert slack.cursor == "1700000100.000200"


def test_includes_thread_replies_when_enabled():
    transport = _make_transport({
        "conversations.history": [
            {
                "ok": True,
                "messages": [
                    {
                        "ts": "1700000000.000100",
                        "thread_ts": "1700000000.000100",
                        "reply_count": 2,
                        "text": "parent",
                    },
                ],
                "response_metadata": {"next_cursor": ""},
            },
        ],
        "conversations.replies": [
            {
                "ok": True,
                "messages": [
                    {"ts": "1700000000.000100", "text": "parent (echoed)"},
                    {"ts": "1700000010.000200", "text": "reply A"},
                    {"ts": "1700000020.000300", "text": "reply B"},
                ],
                "response_metadata": {"next_cursor": ""},
            },
        ],
    })
    slack = SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=["C123"], token="xoxb-secret",
        include_replies=True, transport=transport,
    )
    types = [e.source_object_type for e in slack.fetch()]
    assert types == ["message", "reply", "reply"]


def test_raises_on_slack_error():
    transport = _make_transport({
        "conversations.history": [{"ok": False, "error": "invalid_auth"}],
    })
    slack = SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=["C123"], token="bad", transport=transport,
    )
    with pytest.raises(RuntimeError, match="invalid_auth"):
        list(slack.fetch())


def test_auth_header_present():
    slack = SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=[], token="xoxb-secret",
    )
    assert slack._headers()["Authorization"] == "Bearer xoxb-secret"


def test_cursor_used_as_oldest():
    seen: list[str] = []

    def transport(url: str, headers: dict):
        seen.append(url)
        return {"ok": True, "messages": [], "response_metadata": {"next_cursor": ""}}

    slack = SlackConnector(
        tenant_id="t1", source_account_id="acme",
        channels=["C123"], token="t", transport=transport,
    )
    slack.cursor = "1699999999.000000"
    list(slack.fetch())
    assert any("oldest=1699999999.000000" in u for u in seen)
