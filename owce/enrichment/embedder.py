"""Hash-based embedder and vector index writer.

The embedder produces deterministic pseudo-embeddings (no model required)
so tests and demos run offline. For real semantic search swap in an
implementation backed by sentence-transformers / OpenAI / Voyage / etc.
"""

from __future__ import annotations

import hashlib
from typing import Any

from owce.enrichment.base import Enricher
from owce.models import WorkObject
from owce.storage.base import VectorIndex


class HashingEmbedder:
    """Deterministic ``text -> list[float]`` function.

    Splits text on whitespace, hashes each token into ``dim`` buckets and
    normalises. The result is a sparse, length-stable vector that is
    surprisingly useful for keyword-style nearest-neighbour search.
    """

    def __init__(self, dim: int = 128) -> None:
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        """Return a deterministic, L2-normalised pseudo-embedding of ``text``."""
        vec = [0.0] * self.dim
        for token in text.lower().split():
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h >> 1) % 2 == 0 else -1.0
            vec[idx] += sign
        # L2 normalise so cosine == dot product.
        norm = sum(v * v for v in vec) ** 0.5
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


class VectorIndexWriter(Enricher):
    """Embed each :class:`WorkObject` and push it to a vector index."""

    def __init__(self, embedder: HashingEmbedder, index: VectorIndex) -> None:
        self.embedder = embedder
        self.index = index

    def applies_to(self, record: Any) -> bool:
        """Run on any :class:`WorkObject` that has text to embed."""
        return isinstance(record, WorkObject) and bool(record.title or record.content)

    def enrich(self, record: Any) -> None:
        """Compute an embedding for the record and upsert it into the vector index."""
        assert isinstance(record, WorkObject)
        text = f"{record.title}\n{record.content}".strip()
        embedding = self.embedder.embed(text)
        self.index.upsert(
            record.id,
            embedding,
            metadata={
                "tenant_id": record.tenant_id,
                "type": record.type,
                "subtype": record.subtype,
                "title": record.title,
                "permissions": list(record.permissions),
            },
        )
