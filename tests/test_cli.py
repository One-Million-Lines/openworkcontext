"""Tests for the CLI entry point."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from owce.cli import main


@pytest.fixture
def config_file(tmp_path: Path) -> Path:
    cfg = tmp_path / "cfg.py"
    cfg.write_text(textwrap.dedent("""
        from owce import Engine
        from owce.connectors.webhook import WebhookConnector

        engine = Engine()
        wh = WebhookConnector(tenant_id="t1", source_account_id="acme")
        wh.deliver("1", {"title": "Hello", "content": "World"})
        engine.connectors.append(wh)
    """))
    return cfg


def test_ingest_command(config_file, capsys):
    rc = main(["ingest", "--config", str(config_file)])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["stored"] >= 1


def test_search_command(config_file, capsys):
    # First ingest, then search using the same config file
    main(["ingest", "--config", str(config_file)])
    capsys.readouterr()  # discard ingest output
    rc = main([
        "search", "--config", str(config_file),
        "--tenant", "t1", "--query", "hello",
    ])
    assert rc == 0
    captured = capsys.readouterr().out
    payload = json.loads(captured)
    assert isinstance(payload, list)
