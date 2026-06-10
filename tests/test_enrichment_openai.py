"""Unit tests for the OpenAI enrichers using mock clients (no network)."""

from __future__ import annotations

from types import SimpleNamespace

from owce.enrichment.openai_llm import OpenAIEmbedder, OpenAISummarizer
from owce.models import WorkObject


class _MockChat:
    def __init__(self, text):
        self._text = text

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        msg = SimpleNamespace(content=self._text)
        choice = SimpleNamespace(message=msg)
        return SimpleNamespace(choices=[choice])


class _MockEmbed:
    def __init__(self, vec):
        self._vec = vec

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return SimpleNamespace(data=[SimpleNamespace(embedding=self._vec)])


def test_summarizer_writes_summary():
    chat = _MockChat("Short summary.")
    client = SimpleNamespace(chat=SimpleNamespace(completions=chat))
    s = OpenAISummarizer(client=client)
    wo = WorkObject(id="w1", tenant_id="t1", content="Long content goes here.")
    assert s.applies_to(wo)
    s.enrich(wo)
    assert wo.summary == "Short summary."
    assert chat.last_kwargs["model"] == "gpt-4o-mini"


def test_summarizer_skips_when_summary_present():
    s = OpenAISummarizer(client=object())
    wo = WorkObject(id="w1", tenant_id="t1", content="x", summary="already")
    assert not s.applies_to(wo)


def test_embedder_returns_vector_and_respects_dim_override():
    em = _MockEmbed([0.1, 0.2, 0.3])
    client = SimpleNamespace(embeddings=em)
    e = OpenAIEmbedder(dim=3, client=client)
    out = e.embed("hello")
    assert out == [0.1, 0.2, 0.3]
    assert em.last_kwargs["dimensions"] == 3
