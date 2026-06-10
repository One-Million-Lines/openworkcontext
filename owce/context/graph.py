"""Lightweight graph view over :class:`Relationship` records."""

from __future__ import annotations

from dataclasses import dataclass

from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.base import MetadataStorage


@dataclass
class GraphNeighborhood:
    """One-hop neighbourhood around a node, returned by :class:`GraphService`."""

    center_id: str
    nodes: list
    edges: list


class GraphService:
    """Walk one-hop neighbourhoods around an entity or object id.

    For multi-hop traversal or PageRank-style queries plug a real graph
    database (e.g. Neo4j) by writing a different service on top of the
    same :class:`Relationship` records.
    """

    def __init__(self, storage: MetadataStorage, policy: PermissionPolicy) -> None:
        self.storage = storage
        self.policy = policy

    def neighborhood(self, identity: Identity, node_id: str, limit: int = 100) -> GraphNeighborhood:
        """Return all directly connected nodes and edges around ``node_id``."""
        outgoing = self.storage.query(
            "relationship",
            filters={"tenant_id": identity.tenant_id, "from_id": node_id},
            limit=limit,
        )
        incoming = self.storage.query(
            "relationship",
            filters={"tenant_id": identity.tenant_id, "to_id": node_id},
            limit=limit,
        )
        edges = outgoing + incoming

        node_ids: set[str] = {node_id}
        for e in edges:
            node_ids.add(getattr(e, "from_id", "") if not isinstance(e, dict) else e.get("from_id", ""))
            node_ids.add(getattr(e, "to_id", "") if not isinstance(e, dict) else e.get("to_id", ""))

        nodes = []
        for nid in node_ids:
            for kind in ("entity", "workobject"):
                rec = self.storage.get(kind, nid)
                if rec is not None:
                    nodes.append(rec)
                    break

        return GraphNeighborhood(
            center_id=node_id,
            nodes=self.policy.filter_records(identity, nodes),
            edges=edges,
        )
