"""Base class every connector must implement.

A connector is the only piece of code that knows about an external
system. It produces :class:`owce.envelope.RawEvent` instances and never
touches the canonical model directly.

A minimal connector implements just :meth:`fetch`. For real-time
delivery override :meth:`listen`; for incremental syncs use
:attr:`cursor` to persist a "where I was" marker.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable

from owce.envelope import RawEvent


class Connector(ABC):
    """Abstract connector contract.

    Implementations should be **stateless** between calls except for the
    :attr:`cursor` value, which the runtime persists for them.
    """

    #: Stable connector name. Used as the ``source`` field of every event.
    name: str = "connector"

    def __init__(self, tenant_id: str, source_account_id: str, **config) -> None:
        self.tenant_id = tenant_id
        self.source_account_id = source_account_id
        self.config = config
        self.cursor: str | None = None

    @abstractmethod
    def fetch(self) -> Iterable[RawEvent]:
        """Yield events for the current sync cycle."""

    def listen(self) -> Iterable[RawEvent]:  # pragma: no cover - optional
        """Optional streaming entry point. Default raises ``NotImplementedError``."""
        raise NotImplementedError(f"{self.name} does not support real-time listen()")

    # Convenience helper so connector code stays terse.
    def make_event(
        self,
        source_object_type: str,
        source_object_id: str,
        raw_payload: dict,
        operation: str = "upserted",
        url: str | None = None,
    ) -> RawEvent:
        """Construct a ``RawEvent`` with this connector's defaults filled in."""
        return RawEvent(
            tenant_id=self.tenant_id,
            source=self.name,
            source_account_id=self.source_account_id,
            source_object_type=source_object_type,
            source_object_id=source_object_id,
            operation=operation,
            raw_payload=raw_payload,
            url=url,
        )
