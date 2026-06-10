"""Tiny deterministic summarizers.

These are stand-ins so the rest of the system can be exercised without
pulling an LLM dependency. Swap with an LLM-backed implementation by
implementing :class:`owce.enrichment.base.Enricher`.
"""

from __future__ import annotations

import re
from typing import Any

from owce.enrichment.base import Enricher
from owce.models import WorkObject

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


class FirstSentenceSummarizer(Enricher):
    """Use the first sentence of ``content`` as the ``summary`` field.

    Only writes when ``summary`` is empty so user-provided summaries are
    preserved.
    """

    def __init__(self, max_chars: int = 280) -> None:
        self.max_chars = max_chars

    def applies_to(self, record: Any) -> bool:
        """Run only for :class:`WorkObject` records that have content but no summary."""
        return isinstance(record, WorkObject) and not record.summary and bool(record.content)

    def enrich(self, record: Any) -> None:
        """Set ``record.summary`` to the first sentence of ``record.content``."""
        assert isinstance(record, WorkObject)
        first = _SENT_SPLIT.split(record.content.strip(), maxsplit=1)[0]
        record.summary = first[: self.max_chars].strip()
