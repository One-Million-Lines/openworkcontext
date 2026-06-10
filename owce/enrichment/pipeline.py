"""Ordered enrichment pipeline."""

from __future__ import annotations

import logging
from typing import Any, Iterable

from owce.enrichment.base import Enricher

logger = logging.getLogger(__name__)


class EnrichmentPipeline:
    """Run a list of :class:`Enricher` instances against each record."""

    def __init__(self, enrichers: Iterable[Enricher] | None = None) -> None:
        self._enrichers: list[Enricher] = list(enrichers or [])

    def add(self, enricher: Enricher) -> None:
        """Append an enricher to the end of the pipeline."""
        self._enrichers.append(enricher)

    def enrich(self, record: Any) -> None:
        """Run every applicable enricher on ``record``.

        Exceptions are caught and logged so a buggy enricher cannot break
        the whole ingestion pipeline.
        """
        for enr in self._enrichers:
            if not enr.applies_to(record):
                continue
            try:
                enr.enrich(record)
            except Exception:  # noqa: BLE001 - boundary
                logger.exception("Enricher %s failed on record", type(enr).__name__)
