"""End-to-end ingestion pipeline.

The pipeline glues the moving parts together:

    Connector -> Queue -> Validation -> Deduplication
              -> Normalization -> Enrichment -> Storage

It is intentionally small (~50 lines of real logic) because every
component is pluggable.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Iterable

from owce.connectors.base import Connector
from owce.envelope import RawEvent
from owce.ingestion.deduplication import Deduplicator
from owce.ingestion.queue import InMemoryQueue, Queue
from owce.ingestion.validation import ValidationError, validate_event

logger = logging.getLogger(__name__)


@dataclass
class IngestionStats:
    """Counters returned by :meth:`IngestionPipeline.run`."""

    fetched: int = 0
    duplicates: int = 0
    invalid: int = 0
    normalized: int = 0
    stored: int = 0


class IngestionPipeline:
    """Coordinate connectors, queue, normalization, enrichment and storage."""

    def __init__(
        self,
        normalizer,                       # owce.normalization.NormalizationRegistry
        enricher,                         # owce.enrichment.EnrichmentPipeline
        storage,                          # owce.storage.MetadataStorage
        object_store=None,                # owce.storage.ObjectStore | None
        queue: Queue | None = None,
        deduplicator: Deduplicator | None = None,
    ) -> None:
        self.normalizer = normalizer
        self.enricher = enricher
        self.storage = storage
        self.object_store = object_store
        self.queue: Queue = queue or InMemoryQueue()
        self.deduplicator = deduplicator or Deduplicator()

    # ------------------------------------------------------------ public
    def submit(self, events: Iterable[RawEvent]) -> None:
        """Push events onto the queue without processing them yet."""
        for ev in events:
            self.queue.put(ev)

    def pull_from(self, connector: Connector) -> None:
        """Fetch from a connector and enqueue its events."""
        self.submit(connector.fetch())

    def run(self) -> IngestionStats:
        """Drain the queue and process every event. Returns counters."""
        stats = IngestionStats()
        for event in self.queue.drain():
            stats.fetched += 1
            try:
                validate_event(event)
            except ValidationError as exc:
                stats.invalid += 1
                logger.warning("Dropping invalid event: %s", exc)
                continue

            if self.deduplicator.seen(event):
                stats.duplicates += 1
                continue

            # Optionally archive raw payload for traceability.
            if self.object_store is not None:
                key = f"raw/{event.tenant_id}/{event.source}/{event.source_object_id}.json"
                self.object_store.put(key, str(event.to_dict()).encode("utf-8"), content_type="application/json")

            produced = self.normalizer.normalize(event)
            stats.normalized += len(produced)

            for record in produced:
                self.enricher.enrich(record)
                kind = type(record).__name__.lower()
                self.storage.upsert(kind, record)
                stats.stored += 1

        return stats
