"""Modular enrichment pipeline (summaries, entities, embeddings, ...)."""

from owce.enrichment.base import Enricher
from owce.enrichment.embedder import HashingEmbedder, VectorIndexWriter
from owce.enrichment.entity_extractor import KeywordEntityExtractor
from owce.enrichment.pipeline import EnrichmentPipeline
from owce.enrichment.summarizer import FirstSentenceSummarizer

__all__ = [
    "Enricher",
    "EnrichmentPipeline",
    "FirstSentenceSummarizer",
    "KeywordEntityExtractor",
    "HashingEmbedder",
    "VectorIndexWriter",
]
