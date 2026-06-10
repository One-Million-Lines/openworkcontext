"""Unit tests for the Notion connector (no network)."""

from __future__ import annotations

from owce.connectors.notion import NotionConnector


def _queued_transport(responses: list[dict]):
    calls: list[tuple[str, str, dict, dict | None]] = []

    def transport(method, url, headers, body):
        calls.append((method, url, headers, body))
        if responses:
            return responses.pop(0)
        return {"results": [], "has_more": False, "next_cursor": None}

    transport.calls = calls  # type: ignore[attr-defined]
    return transport


def test_emits_page_events_and_advances_cursor():
    transport = _queued_transport([
        {
            "results": [
                {
                    "object": "page",
                    "id": "p1",
                    "last_edited_time": "2025-01-01T00:00:00.000Z",
                    "url": "https://notion.so/p1",
                },
                {
                    "object": "page",
                    "id": "p2",
                    "last_edited_time": "2025-01-02T00:00:00.000Z",
                    "url": "https://notion.so/p2",
                },
            ],
            "has_more": False,
            "next_cursor": None,
        },
    ])
    n = NotionConnector(
        tenant_id="t1", source_account_id="acme",
        token="secret_x", transport=transport,
    )
    events = list(n.fetch())
    assert [e.source_object_id for e in events] == ["p1", "p2"]
    assert events[0].source == "notion"
    assert events[0].url == "https://notion.so/p1"
    assert n.cursor == "2025-01-02T00:00:00.000Z"


def test_skips_databases_unless_enabled():
    payload = {
        "results": [
            {"object": "database", "id": "d1",
             "last_edited_time": "2025-01-01T00:00:00.000Z"},
            {"object": "page", "id": "p1",
             "last_edited_time": "2025-01-01T00:00:00.000Z"},
        ],
        "has_more": False,
        "next_cursor": None,
    }

    n1 = NotionConnector(
        tenant_id="t1", source_account_id="a", token="t",
        transport=_queued_transport([dict(payload)]),
    )
    assert [e.source_object_type for e in n1.fetch()] == ["page"]

    n2 = NotionConnector(
        tenant_id="t1", source_account_id="a", token="t",
        include_databases=True,
        transport=_queued_transport([dict(payload)]),
    )
    assert [e.source_object_type for e in n2.fetch()] == ["database", "page"]


def test_pagination_follows_next_cursor():
    transport = _queued_transport([
        {
            "results": [{"object": "page", "id": "p1",
                         "last_edited_time": "2025-01-01T00:00:00.000Z"}],
            "has_more": True,
            "next_cursor": "abc",
        },
        {
            "results": [{"object": "page", "id": "p2",
                         "last_edited_time": "2025-01-02T00:00:00.000Z"}],
            "has_more": False,
            "next_cursor": None,
        },
    ])
    n = NotionConnector(tenant_id="t1", source_account_id="a",
                        token="t", transport=transport)
    ids = [e.source_object_id for e in n.fetch()]
    assert ids == ["p1", "p2"]
    # second call must carry start_cursor=abc
    assert transport.calls[1][3]["start_cursor"] == "abc"


def test_existing_cursor_filters_out_older_items():
    transport = _queued_transport([
        {
            "results": [
                {"object": "page", "id": "old",
                 "last_edited_time": "2024-01-01T00:00:00.000Z"},
                {"object": "page", "id": "new",
                 "last_edited_time": "2025-06-01T00:00:00.000Z"},
            ],
            "has_more": False,
            "next_cursor": None,
        },
    ])
    n = NotionConnector(tenant_id="t1", source_account_id="a",
                        token="t", transport=transport)
    n.cursor = "2025-01-01T00:00:00.000Z"
    ids = [e.source_object_id for e in n.fetch()]
    assert ids == ["new"]


def test_required_headers_present():
    n = NotionConnector(tenant_id="t1", source_account_id="a", token="secret_x")
    h = n._headers()
    assert h["Authorization"] == "Bearer secret_x"
    assert h["Notion-Version"]
    assert h["Content-Type"] == "application/json"
