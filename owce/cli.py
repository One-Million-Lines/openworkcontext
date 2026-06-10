"""Command-line interface for OWCE.

Usage::

    python -m owce search --tenant t1 --query "odoo migration"
    python -m owce ingest --config path/to/config.py
    python -m owce serve --host 127.0.0.1 --port 8000

The CLI is intentionally minimal: it exists to make demos and ad-hoc
operational tasks easy. For production workflows compose the engine
directly in your own application.

The ``ingest`` and ``serve`` commands load a Python config module that
exposes a top-level ``engine`` attribute (an :class:`owce.Engine`
instance). This avoids inventing yet another YAML/JSON schema and keeps
configuration in the same language as the project.

Example config file (``my_owce_config.py``)::

    from owce import Engine
    from owce.connectors.github import GitHubIssuesConnector
    import os

    engine = Engine()
    engine.connectors.append(
        GitHubIssuesConnector(
            tenant_id="t1", source_account_id="acme",
            repos=["openai/openai-python"], token=os.environ.get("GITHUB_TOKEN"),
        )
    )
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from owce import Engine
from owce.permissions.policy import Identity


def _load_engine(config_path: str) -> Engine:
    """Import a Python file and return its ``engine`` attribute."""
    path = Path(config_path).resolve()
    if not path.exists():
        raise SystemExit(f"Config file not found: {path}")
    spec = importlib.util.spec_from_file_location("owce_user_config", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Could not load config: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "engine"):
        raise SystemExit(f"{path} must define a top-level 'engine' attribute.")
    if not isinstance(module.engine, Engine):
        raise SystemExit("'engine' must be an owce.Engine instance.")
    return module.engine


def _jsonable(value: Any) -> Any:
    """Recursively coerce dataclasses, sets, etc. to JSON-friendly values."""
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    return value


def _cmd_ingest(args: argparse.Namespace) -> int:
    engine = _load_engine(args.config)
    stats = engine.run()
    print(json.dumps(asdict(stats), indent=2))
    engine.close()
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    engine = _load_engine(args.config) if args.config else Engine()
    identity = Identity(user_id=args.user or "cli", tenant_id=args.tenant, is_superuser=True)
    if args.semantic:
        hits = engine.search.semantic(identity, args.query, top_k=args.limit)
    else:
        hits = engine.search.keyword(identity, args.query, limit=args.limit)
    print(json.dumps(_jsonable([h.__dict__ for h in hits]), indent=2))
    engine.close()
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    engine = _load_engine(args.config)
    try:
        from owce.outputs.api import build_app
    except RuntimeError as exc:
        raise SystemExit(str(exc))
    try:
        import uvicorn  # type: ignore
    except ImportError as exc:
        raise SystemExit(
            "uvicorn is required to serve. Install with: pip install 'owce[api]'"
        ) from exc
    app = build_app(engine)
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level ``argparse`` parser."""
    p = argparse.ArgumentParser(prog="owce", description="Open Work Context Engine CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest", help="Run one ingestion cycle.")
    ing.add_argument("--config", required=True, help="Path to a Python config file with `engine`.")
    ing.set_defaults(func=_cmd_ingest)

    sea = sub.add_parser("search", help="Run a keyword or semantic search.")
    sea.add_argument("--config", help="Optional config file (for custom engine).")
    sea.add_argument("--tenant", required=True, help="Tenant id to scope the search.")
    sea.add_argument("--query", required=True, help="Query text.")
    sea.add_argument("--user", help="User id (defaults to 'cli').")
    sea.add_argument("--limit", type=int, default=10)
    sea.add_argument("--semantic", action="store_true", help="Use vector search instead of keyword.")
    sea.set_defaults(func=_cmd_search)

    ser = sub.add_parser("serve", help="Run the FastAPI read-only HTTP layer.")
    ser.add_argument("--config", required=True, help="Path to a Python config file with `engine`.")
    ser.add_argument("--host", default="127.0.0.1")
    ser.add_argument("--port", type=int, default=8000)
    ser.set_defaults(func=_cmd_serve)

    return p


def main(argv: list[str] | None = None) -> int:
    """Entry point used by ``python -m owce`` and the ``owce`` console script."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
