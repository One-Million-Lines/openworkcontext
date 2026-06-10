"""Pluggable mapper from ``RawEvent`` to canonical records.

A *normalizer* is a callable ``(RawEvent) -> list[record]``. The registry
chooses one based on ``(source, source_object_type)``. If no specialised
normalizer is registered, a generic mapper produces a single
:class:`WorkObject` so the pipeline never silently drops data.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable

from owce.envelope import RawEvent
from owce.models import SourceReference, WorkObject

Normalizer = Callable[[RawEvent], Iterable[Any]]


def default_normalizer(event: RawEvent) -> list[Any]:
    """Generic mapper used when no specialised normalizer is registered.

    Produces a :class:`SourceReference` and a :class:`WorkObject` that
    captures the title (best-effort) and dumps the rest into ``metadata``.
    """
    payload = event.raw_payload or {}
    title = (
        payload.get("title")
        or payload.get("subject")
        or payload.get("name")
        or event.source_object_id
    )
    content = (
        payload.get("body")
        or payload.get("content")
        or payload.get("description")
        or ""
    )

    src = SourceReference(
        tenant_id=event.tenant_id,
        source=event.source,
        source_account_id=event.source_account_id,
        source_object_type=event.source_object_type,
        source_object_id=event.source_object_id,
        url=event.url,
        fetched_at=event.fetched_at,
    )
    obj = WorkObject(
        tenant_id=event.tenant_id,
        type="object",
        subtype=event.source_object_type,
        title=str(title),
        content=str(content),
        source_refs=[src.id],
        metadata={"raw": payload},
    )
    return [src, obj]


class NormalizationRegistry:
    """Resolves the right :data:`Normalizer` for an event."""

    def __init__(self) -> None:
        self._mappers: dict[tuple[str, str], Normalizer] = {}
        self._fallback: Normalizer = default_normalizer

    def register(self, source: str, object_type: str, normalizer: Normalizer) -> None:
        """Register a specialised mapper for ``(source, object_type)``."""
        self._mappers[(source, object_type)] = normalizer

    def set_fallback(self, normalizer: Normalizer) -> None:
        """Override the generic fallback normalizer."""
        self._fallback = normalizer

    def normalize(self, event: RawEvent) -> list[Any]:
        """Return the list of canonical records produced for ``event``."""
        mapper = self._mappers.get((event.source, event.source_object_type), self._fallback)
        return list(mapper(event))
