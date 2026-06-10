"""Simple keyword-based entity extractor.

A small dictionary of known names is matched against the object content
and matching ids are appended to ``record.entities``. Replace with an
NLP/LLM-based extractor by implementing the same interface.
"""

from __future__ import annotations

import re
from typing import Any

from owce.enrichment.base import Enricher
from owce.models import WorkObject


class KeywordEntityExtractor(Enricher):
    """Look for known entity names inside the record's title and content.

    Parameters
    ----------
    keyword_to_entity_id:
        Mapping from lowercase keyword (or alias) to canonical entity id.
        Matching is case-insensitive and word-boundary aware.
    """

    def __init__(self, keyword_to_entity_id: dict[str, str]) -> None:
        self._map = {k.lower(): v for k, v in keyword_to_entity_id.items()}
        if self._map:
            pattern = r"\b(" + "|".join(re.escape(k) for k in self._map) + r")\b"
            self._regex = re.compile(pattern, re.IGNORECASE)
        else:
            self._regex = None

    def applies_to(self, record: Any) -> bool:
        """Run only against :class:`WorkObject` instances and only if keywords exist."""
        return isinstance(record, WorkObject) and self._regex is not None

    def enrich(self, record: Any) -> None:
        """Append matching entity ids to ``record.entities`` (deduplicated)."""
        assert isinstance(record, WorkObject)
        haystack = f"{record.title}\n{record.content}"
        found: list[str] = []
        for m in self._regex.finditer(haystack):  # type: ignore[union-attr]
            eid = self._map[m.group(1).lower()]
            if eid not in record.entities and eid not in found:
                found.append(eid)
        record.entities.extend(found)
