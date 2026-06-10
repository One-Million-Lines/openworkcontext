"""Read-only MCP (Model Context Protocol) server for OWCE.

Exposes the read-side context services as MCP **tools** so any MCP-aware
agent (Claude Desktop, Cursor, Continue, ...) can query an OWCE
deployment without touching the write path.

The server registers four tools:

* ``search`` – keyword or semantic search across :class:`WorkObject`.
* ``entity_view`` – aggregated view for one entity (related work,
  recent activity, timeline).
* ``timeline`` – timeline events for an entity, newest first.
* ``memory`` – stable memory items for a subject.

All tools require ``tenant_id`` and ``user_id`` (or treat the caller as
a superuser of the tenant when ``allow_superuser=True`` is passed to
:func:`build_server`).

Dependencies:
    Install with ``pip install 'owce[mcp]'`` (pulls in the ``mcp``
    package). The import is lazy so the rest of OWCE keeps working
    without it.

Example::

    from owce import Engine
    from owce.outputs.mcp_server import build_server

    engine = Engine()
    server = build_server(engine, allow_superuser=True)
    server.run()                       # default stdio transport
    # or: server.run(transport="streamable-http")
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any

from owce.engine import Engine
from owce.permissions.policy import Identity


def _to_jsonable(value: Any) -> Any:
    """Recursively convert dataclasses, sets and tuples to JSON-friendly types."""
    if is_dataclass(value):
        return _to_jsonable(asdict(value))
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_jsonable(v) for v in value]
    return value


def build_server(engine: Engine, name: str = "owce", allow_superuser: bool = False):
    """Build and return a configured ``FastMCP`` server.

    Parameters
    ----------
    engine:
        The :class:`owce.Engine` whose context services to expose.
    name:
        MCP server name shown to clients.
    allow_superuser:
        If ``True``, the caller-provided ``user_id`` is treated as a
        superuser of the requested tenant (the permission policy is
        effectively bypassed). Use only for trusted local agents.

    Returns
    -------
    FastMCP
        A server instance with the OWCE tools registered. Call
        ``server.run()`` to start it (defaults to stdio transport).
    """
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore
    except ImportError as exc:  # pragma: no cover - import guard
        raise RuntimeError(
            "mcp is required for the MCP server. Install with: pip install 'owce[mcp]'"
        ) from exc

    mcp = FastMCP(
        name,
        instructions=(
            "Read-only access to the Open Work Context Engine: search work "
            "objects, inspect entities, and read timelines or memory items."
        ),
    )

    def _identity(tenant_id: str, user_id: str) -> Identity:
        return Identity(
            user_id=user_id,
            tenant_id=tenant_id,
            is_superuser=allow_superuser,
        )

    @mcp.tool()
    def search(
        tenant_id: str,
        user_id: str,
        query: str,
        semantic: bool = False,
        limit: int = 10,
    ) -> list[dict]:
        """Search work objects in a tenant.

        Args:
            tenant_id: Tenant scope.
            user_id: Caller's user id (used for permission filtering).
            query: Free-text query.
            semantic: If true, use vector search instead of keyword.
            limit: Max results.
        """
        ident = _identity(tenant_id, user_id)
        if semantic:
            hits = engine.search.semantic(ident, query, top_k=limit)
        else:
            hits = engine.search.keyword(ident, query, limit=limit)
        return _to_jsonable([h.__dict__ for h in hits])

    @mcp.tool()
    def entity_view(tenant_id: str, user_id: str, entity_id: str) -> dict:
        """Return the aggregated view for one entity.

        Args:
            tenant_id: Tenant scope.
            user_id: Caller's user id.
            entity_id: The entity id to inspect.
        """
        view = engine.entities.get(_identity(tenant_id, user_id), entity_id)
        return _to_jsonable(view)

    @mcp.tool()
    def timeline(
        tenant_id: str,
        user_id: str,
        entity_id: str,
        limit: int = 50,
    ) -> list[dict]:
        """Return timeline events related to an entity, newest first."""
        events = engine.timeline.for_entity(
            _identity(tenant_id, user_id), entity_id, limit=limit
        )
        return _to_jsonable(events)

    @mcp.tool()
    def memory(
        tenant_id: str,
        user_id: str,
        subject_id: str,
        limit: int = 50,
    ) -> list[dict]:
        """Return stable memory items recorded for a subject id."""
        items = engine.memory.for_subject(
            _identity(tenant_id, user_id), subject_id, limit=limit
        )
        return _to_jsonable(items)

    return mcp


def run_stdio(engine: Engine, allow_superuser: bool = False) -> None:
    """Convenience wrapper: build the server and run it on stdio."""
    server = build_server(engine, allow_superuser=allow_superuser)
    server.run()
