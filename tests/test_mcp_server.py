"""Tests for the read-only MCP server wrapper.

These tests are skipped if the ``mcp`` package is not installed so that
the default test suite stays dependency-free.
"""

from __future__ import annotations

import pytest

from owce import Engine
from owce.connectors.webhook import WebhookConnector

pytest.importorskip("mcp")


@pytest.fixture
def populated_engine():
    e = Engine()
    wh = WebhookConnector(tenant_id="t1", source_account_id="acme")
    wh.deliver("a", {"title": "Hello world", "content": "First."})
    e.connectors.append(wh)
    e.run()
    yield e
    e.close()


def test_build_server_registers_tools(populated_engine):
    from owce.outputs.mcp_server import build_server

    server = build_server(populated_engine, allow_superuser=True)
    import asyncio
    tools = asyncio.run(server.list_tools())
    names = [t.name for t in tools]
    assert "search" in names
    assert "entity_view" in names
    assert "timeline" in names
    assert "memory" in names
