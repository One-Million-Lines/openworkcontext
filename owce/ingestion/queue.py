"""Pluggable queue used between connectors and the ingestion pipeline.

A queue is an *interface* so users can swap the in-memory implementation
for Redis, RabbitMQ, SQS, NATS, etc. without touching pipeline code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from typing import Iterator

from owce.envelope import RawEvent


class Queue(ABC):
    """Abstract FIFO event queue."""

    @abstractmethod
    def put(self, event: RawEvent) -> None:
        """Enqueue one event."""

    @abstractmethod
    def get(self) -> RawEvent | None:
        """Dequeue one event or return ``None`` if empty."""

    @abstractmethod
    def __len__(self) -> int: ...

    def drain(self) -> Iterator[RawEvent]:
        """Yield and remove every event currently in the queue."""
        while True:
            ev = self.get()
            if ev is None:
                return
            yield ev


class InMemoryQueue(Queue):
    """Simple ``collections.deque``-backed queue. Thread-unsafe."""

    def __init__(self) -> None:
        self._dq: deque[RawEvent] = deque()

    def put(self, event: RawEvent) -> None:
        """Append ``event`` to the end of the queue."""
        self._dq.append(event)

    def get(self) -> RawEvent | None:
        """Pop and return the oldest event, or ``None`` if empty."""
        if not self._dq:
            return None
        return self._dq.popleft()

    def __len__(self) -> int:
        return len(self._dq)
