"""Keyword + vector search service."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.base import MetadataStorage, VectorIndex


@dataclass
class SearchHit:
    """One search result row."""

    object_id: str
    title: str
    summary: str
    score: float
    record: Any


class SearchService:
    """Hybrid search: keyword via storage, semantic via vector index."""

    def __init__(
        self,
        storage: MetadataStorage,
        policy: PermissionPolicy,
        vector_index: VectorIndex | None = None,
        embedder=None,
    ) -> None:
        self.storage = storage
        self.policy = policy
        self.vector_index = vector_index
        self.embedder = embedder

    def keyword(self, identity: Identity, query: str, limit: int = 20) -> list[SearchHit]:
        """Naive substring search over title + content.

        Replace with a real full-text search backend in production by
        registering a custom :class:`MetadataStorage` that implements
        FTS-aware filtering.
        """
        q = (query or "").lower().strip()
        records = self.storage.query(
            "workobject",
            filters={"tenant_id": identity.tenant_id},
            limit=None,
        )
        records = self.policy.filter_records(identity, records)
        hits: list[SearchHit] = []
        for r in records:
            text = f"{getattr(r, 'title', '')} {getattr(r, 'content', '')}".lower()
            if not q or q in text:
                hits.append(
                    SearchHit(
                        object_id=r.id,
                        title=getattr(r, "title", ""),
                        summary=getattr(r, "summary", ""),
                        score=1.0 if q else 0.0,
                        record=r,
                    )
                )
        return hits[:limit]

    def semantic(self, identity: Identity, query: str, top_k: int = 10) -> list[SearchHit]:
        """Vector search; requires both a vector index and an embedder."""
        if self.vector_index is None or self.embedder is None:
            raise RuntimeError("SearchService.semantic requires vector_index and embedder")
        embedding = self.embedder.embed(query)
        raw = self.vector_index.search(
            embedding,
            top_k=top_k * 4,  # over-fetch to allow permission filtering
            filters={"tenant_id": identity.tenant_id},
        )
        hits: list[SearchHit] = []
        for vid, score, meta in raw:
            if not self.policy.can_read(identity, meta.get("permissions") or []):
                continue
            rec = self.storage.get("workobject", vid)
            if rec is None:
                continue
            hits.append(
                SearchHit(
                    object_id=vid,
                    title=getattr(rec, "title", "") or meta.get("title", ""),
                    summary=getattr(rec, "summary", ""),
                    score=score,
                    record=rec,
                )
            )
            if len(hits) >= top_k:
                break
        return hits
