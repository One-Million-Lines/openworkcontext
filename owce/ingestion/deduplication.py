"""Deduplication based on the event :meth:`RawEvent.fingerprint`."""

from __future__ import annotations

from owce.envelope import RawEvent


class Deduplicator:
    """In-process dedup set.

    For distributed deployments back this with Redis / Postgres /
    a Bloom filter; the public interface is just :meth:`seen`.
    """

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def seen(self, event: RawEvent) -> bool:
        """Return ``True`` if this event was already processed before."""
        fp = event.fingerprint()
        if fp in self._seen:
            return True
        self._seen.add(fp)
        return False

    def reset(self) -> None:
        """Forget every fingerprint. Useful in tests."""
        self._seen.clear()
