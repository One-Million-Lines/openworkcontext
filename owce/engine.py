"""High-level facade that wires everything together.

The :class:`Engine` is a convenience class; everything it does can also
be done by composing the lower-level components by hand. Use the engine
to get started fast, and reach for the pieces directly when you want
fine-grained control.
"""

from __future__ import annotations

from typing import Iterable

from owce.connectors.base import Connector
from owce.enrichment.embedder import HashingEmbedder, VectorIndexWriter
from owce.enrichment.entity_extractor import KeywordEntityExtractor
from owce.enrichment.pipeline import EnrichmentPipeline
from owce.enrichment.summarizer import FirstSentenceSummarizer
from owce.ingestion.pipeline import IngestionPipeline, IngestionStats
from owce.ingestion.queue import InMemoryQueue, Queue
from owce.normalization.registry import NormalizationRegistry
from owce.permissions.policy import PermissionPolicy
from owce.context.entity import EntityService
from owce.context.graph import GraphService
from owce.context.memory import MemoryService
from owce.context.search import SearchService
from owce.context.timeline import TimelineService
from owce.storage.base import MetadataStorage, ObjectStore, VectorIndex
from owce.storage.memory import MemoryStorage
from owce.storage.vector import InMemoryVectorIndex


class Engine:
    """One-stop entrypoint for typical OWCE usage.

    Pass your own storage / vector index / object store to swap any
    backend; leave them ``None`` to use the in-memory defaults.

    Example
    -------
    >>> engine = Engine()
    >>> engine.connectors.append(my_connector)
    >>> stats = engine.run()
    """

    def __init__(
        self,
        storage: MetadataStorage | None = None,
        vector_index: VectorIndex | None = None,
        object_store: ObjectStore | None = None,
        queue: Queue | None = None,
        embedder: HashingEmbedder | None = None,
        enrichers: Iterable | None = None,
    ) -> None:
        self.storage = storage or MemoryStorage()
        self.storage.initialize()
        self.vector_index = vector_index or InMemoryVectorIndex()
        self.object_store = object_store
        self.queue = queue or InMemoryQueue()
        self.embedder = embedder or HashingEmbedder()

        # Normalization registry – default normalizer handles unknown sources.
        self.normalizer = NormalizationRegistry()

        # Default enrichment chain. Users can add or replace via .enrichment.
        self.enrichment = EnrichmentPipeline(
            enrichers
            or [
                FirstSentenceSummarizer(),
                VectorIndexWriter(self.embedder, self.vector_index),
            ]
        )

        # Permission policy and services.
        self.policy = PermissionPolicy(self.storage)
        self.search = SearchService(self.storage, self.policy, self.vector_index, self.embedder)
        self.entities = EntityService(self.storage, self.policy)
        self.timeline = TimelineService(self.storage, self.policy)
        self.memory = MemoryService(self.storage, self.policy)
        self.graph = GraphService(self.storage, self.policy)

        # Ingestion pipeline.
        self.ingestion = IngestionPipeline(
            normalizer=self.normalizer,
            enricher=self.enrichment,
            storage=self.storage,
            object_store=self.object_store,
            queue=self.queue,
        )

        self.connectors: list[Connector] = []

    # ------------------------------------------------------------ wiring
    def register_entity_keywords(self, mapping: dict[str, str]) -> None:
        """Convenience for adding a :class:`KeywordEntityExtractor`."""
        self.enrichment.add(KeywordEntityExtractor(mapping))

    # ------------------------------------------------------------ run
    def run(self) -> IngestionStats:
        """Pull from every connector and process the queue.

        Returns
        -------
        IngestionStats
            Counters for the cycle.
        """
        for c in self.connectors:
            self.ingestion.pull_from(c)
        return self.ingestion.run()

    def close(self) -> None:
        """Release storage resources."""
        self.storage.close()
