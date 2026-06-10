"""Lightweight in-memory webhook connector.

Real deployments wrap an HTTP framework (FastAPI, Flask, ...) and call
:meth:`deliver` from a request handler. This base class focuses on
the connector contract and does not bind OWCE to any web framework.
"""

from __future__ import annotations

from collections import deque
from typing import Iterable

from owce.connectors.base import Connector
from owce.envelope import RawEvent


class WebhookConnector(Connector):
    """Buffer events submitted from external code, deliver them on ``fetch``."""

    name = "webhook"

    def __init__(self, tenant_id: str, source_account_id: str, object_type: str = "event") -> None:
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.object_type = object_type
        self._buffer: deque[RawEvent] = deque()

    def deliver(self, external_id: str, payload: dict, operation: str = "upserted") -> None:
        """Queue a new event coming from the outside world."""
        self._buffer.append(
            self.make_event(
                source_object_type=self.object_type,
                source_object_id=external_id,
                raw_payload=payload,
                operation=operation,
            )
        )

    def fetch(self) -> Iterable[RawEvent]:
        """Yield every buffered event then clear the buffer."""
        while self._buffer:
            yield self._buffer.popleft()
