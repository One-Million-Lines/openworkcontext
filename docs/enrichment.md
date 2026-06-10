# Enrichment

Enrichment runs **after** normalization, **before** storage. Each
`Enricher` is a tiny object that decides whether it applies to a record
and, if so, mutates it.

## The default chain

```python
[
    FirstSentenceSummarizer(),   # naive heuristic, no LLM
    EntityKeywordExtractor(),    # links records to known entities
    VectorIndexWriter(           # writes embeddings to the VectorIndex
        embedder=HashingEmbedder(dim=128),
        index=engine.vector_index,
    ),
]
```

All three are dependency-free and useful for development.

## Plug in real LLMs

```bash
pip install 'owce[llm-openai]'
```

```python
from owce.enrichment.openai_llm import OpenAISummarizer, OpenAIEmbedder
from owce.enrichment.embedder import VectorIndexWriter
from owce.enrichment.pipeline import EnrichmentPipeline

engine.enrichment = EnrichmentPipeline([
    OpenAISummarizer(model="gpt-4o-mini"),
    VectorIndexWriter(
        embedder=OpenAIEmbedder(model="text-embedding-3-small"),
        index=engine.vector_index,
    ),
])
```

`OPENAI_API_KEY` must be in the environment, or pass `client=` directly.

## Write your own enricher

```python
from owce.enrichment.base import Enricher
from owce.models import WorkObject

class LanguageDetector(Enricher):
    def applies_to(self, record):
        return isinstance(record, WorkObject) and record.content

    def enrich(self, record, context):
        record.metadata.setdefault("lang", _detect(record.content))
```

Append it to `engine.enrichment.enrichers` and it runs on every cycle.
