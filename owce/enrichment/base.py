"""Base classes for enrichment plug-ins."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Enricher(ABC):
    """Inspect / annotate a single canonical record in place.

    Enrichers are intentionally synchronous and side-effect-free apart
    from their target record (and optional external writes, like pushing
    embeddings to a vector index). They should be cheap and composable.
    """

    @abstractmethod
    def applies_to(self, record: Any) -> bool:
        """Return ``True`` if this enricher should run on ``record``."""

    @abstractmethod
    def enrich(self, record: Any) -> None:
        """Mutate ``record`` to add additional context. Must be idempotent."""
