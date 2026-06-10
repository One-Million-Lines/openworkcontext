"""Optional FastAPI HTTP layer.

This module is *imported* by the user only when they have FastAPI
installed (``pip install owce[api]``). The core never imports it.
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any

from owce.engine import Engine
from owce.permissions.policy import Identity


def _ser(obj: Any):
    if is_dataclass(obj):
        return asdict(obj)
    if isinstance(obj, list):
        return [_ser(x) for x in obj]
    return obj


def build_app(engine: Engine):  # pragma: no cover - thin glue
    """Return a FastAPI app exposing read-only context endpoints.

    Authentication is intentionally *not* implemented: integrate the
    returned app with your own auth middleware and resolve a real
    :class:`Identity` from the request before calling the engine.
    """
    try:
        from fastapi import FastAPI, HTTPException
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Install `owce[api]` to use the HTTP layer") from exc

    app = FastAPI(title="OWCE Context API")

    def _identity(tenant_id: str, user_id: str = "anonymous") -> Identity:
        return Identity(user_id=user_id, tenant_id=tenant_id)

    @app.get("/search")
    def search(tenant_id: str, q: str = "", limit: int = 20):
        """Keyword search across all WorkObjects in the tenant."""
        hits = engine.search.keyword(_identity(tenant_id), q, limit=limit)
        return {"results": [_ser(h) for h in hits]}

    @app.get("/entities/{entity_id}")
    def entity(entity_id: str, tenant_id: str):
        """Aggregated entity view (entity + related objects + activity + timeline)."""
        view = engine.entities.get(_identity(tenant_id), entity_id)
        if view is None:
            raise HTTPException(status_code=404, detail="entity not found")
        return _ser(view)

    @app.get("/timeline/{entity_id}")
    def timeline(entity_id: str, tenant_id: str, limit: int = 50):
        """Timeline events related to ``entity_id``, newest first."""
        return {"events": _ser(engine.timeline.for_entity(_identity(tenant_id), entity_id, limit=limit))}

    @app.get("/memory/{entity_id}")
    def memory(entity_id: str, tenant_id: str, limit: int = 50):
        """Stable memory items recorded for ``entity_id``."""
        return {"items": _ser(engine.memory.for_subject(_identity(tenant_id), entity_id, limit=limit))}

    @app.get("/graph/{node_id}")
    def graph(node_id: str, tenant_id: str, limit: int = 100):
        """One-hop graph neighbourhood around ``node_id``."""
        return _ser(engine.graph.neighborhood(_identity(tenant_id), node_id, limit=limit))

    return app
