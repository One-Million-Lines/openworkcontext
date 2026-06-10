"""OpenAI-backed enrichers.

These plug-ins replace :class:`FirstSentenceSummarizer` and
:class:`HashingEmbedder` with real LLM / embedding calls. They are
optional and require the ``openai`` Python package
(install with ``pip install 'owce[llm-openai]'``).

Both classes accept any object with a ``chat.completions.create`` /
``embeddings.create`` interface so you can pass a mock during testing or
point them at an OpenAI-compatible endpoint (Azure OpenAI, Together,
local vLLM, ...).
"""

from __future__ import annotations

import os
from typing import Any

from owce.enrichment.base import Enricher
from owce.models import WorkObject


def _default_client():
    try:
        from openai import OpenAI  # type: ignore
    except ImportError as exc:  # pragma: no cover - import guard
        raise RuntimeError(
            "openai package is required. Install with: pip install 'owce[llm-openai]'"
        ) from exc
    return OpenAI()


class OpenAISummarizer(Enricher):
    """Summarise :class:`WorkObject` content using an OpenAI chat model.

    Parameters
    ----------
    model:
        Chat model name (default ``gpt-4o-mini``).
    max_chars:
        Truncate the input content to this many characters before sending.
    instruction:
        Override the system prompt.
    client:
        Optional pre-built OpenAI client (or any object exposing
        ``chat.completions.create``). When omitted, an ``openai.OpenAI``
        client is constructed lazily using the standard environment
        variables (``OPENAI_API_KEY`` etc.).
    """

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        max_chars: int = 4000,
        instruction: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.max_chars = max_chars
        self.instruction = instruction or (
            "Summarise the following work item in one or two short sentences. "
            "Be neutral, factual, and avoid speculation."
        )
        self._client = client

    def applies_to(self, record: Any) -> bool:
        """Run only on :class:`WorkObject` instances that have content but no summary."""
        return isinstance(record, WorkObject) and not record.summary and bool(record.content)

    def enrich(self, record: Any) -> None:
        """Call the chat completion API and write the result to ``record.summary``."""
        assert isinstance(record, WorkObject)
        client = self._client or _default_client()
        text = record.content[: self.max_chars]
        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.instruction},
                {"role": "user", "content": text},
            ],
            temperature=0.2,
        )
        record.summary = (resp.choices[0].message.content or "").strip()


class OpenAIEmbedder:
    """Embedder backed by OpenAI ``embeddings`` endpoint.

    Parameters
    ----------
    model:
        Embedding model name (default ``text-embedding-3-small``, 1536 dims).
    dim:
        Optional dimension override (only honoured by ``text-embedding-3-*``).
    client:
        Pre-built OpenAI client (or anything exposing ``embeddings.create``).
    """

    def __init__(
        self,
        model: str = "text-embedding-3-small",
        dim: int | None = None,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.dim = dim
        self._client = client

    def embed(self, text: str) -> list[float]:
        """Return the embedding vector for ``text``."""
        client = self._client or _default_client()
        kwargs: dict[str, Any] = {"model": self.model, "input": text}
        if self.dim is not None:
            kwargs["dimensions"] = self.dim
        resp = client.embeddings.create(**kwargs)
        return list(resp.data[0].embedding)


def from_env_or_none():
    """Convenience: build (summarizer, embedder) if ``OPENAI_API_KEY`` is set.

    Returns ``(None, None)`` when the env var is missing so callers can
    fall back to the in-process defaults during local development.
    """
    if not os.environ.get("OPENAI_API_KEY"):
        return None, None
    return OpenAISummarizer(), OpenAIEmbedder()
