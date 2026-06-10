"""Ingestion pipeline: queue, deduplication, validation, dispatch."""

from owce.ingestion.deduplication import Deduplicator
from owce.ingestion.pipeline import IngestionPipeline
from owce.ingestion.queue import InMemoryQueue, Queue
from owce.ingestion.validation import ValidationError, validate_event

__all__ = [
    "Deduplicator",
    "IngestionPipeline",
    "InMemoryQueue",
    "Queue",
    "ValidationError",
    "validate_event",
]
