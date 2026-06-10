"""Built-in in-memory :class:`VectorIndex`.

Uses pure-Python cosine similarity – no NumPy required. Plug a real
vector database (pgvector, Qdrant, Weaviate, Pinecone ...) by writing a
small adapter that satisfies :class:`owce.storage.base.VectorIndex`.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from owce.storage._filters import match
from owce.storage.base import VectorIndex


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity in ``[-1, 1]``; returns ``0.0`` for zero vectors."""
    if len(a) != len(b):
        raise ValueError(f"Vector dim mismatch: {len(a)} vs {len(b)}")
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))


class InMemoryVectorIndex(VectorIndex):
    """Linear-scan cosine index. Fine up to a few hundred thousand items."""

    def __init__(self) -> None:
        self._vectors: dict[str, tuple[list[float], dict[str, Any]]] = {}

    def upsert(self, vector_id: str, embedding: Sequence[float], metadata: dict[str, Any]) -> None:
        """Store or replace one vector and its metadata."""
        self._vectors[vector_id] = (list(embedding), dict(metadata))

    def delete(self, vector_id: str) -> None:
        """Remove one vector; missing ids are a no-op."""
        self._vectors.pop(vector_id, None)

    def search(
        self,
        embedding: Sequence[float],
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, float, dict[str, Any]]]:
        """Return the ``top_k`` most similar vectors after applying filters."""
        scored: list[tuple[str, float, dict[str, Any]]] = []
        for vid, (vec, meta) in self._vectors.items():
            if filters and not match(meta, filters):
                continue
            scored.append((vid, _cosine(embedding, vec), meta))
        scored.sort(key=lambda t: t[1], reverse=True)
        return scored[:top_k]
