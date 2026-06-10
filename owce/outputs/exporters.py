"""Simple JSON / NDJSON exporters.

These functions do not import any optional dependency, so they ship with
the core. Backends with native bulk export (Parquet, warehouse copy)
should live in optional sub-packages.
"""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from typing import Iterable


def _to_dict(rec):
    if is_dataclass(rec):
        return asdict(rec)
    if isinstance(rec, dict):
        return rec
    raise TypeError(f"Cannot serialise {type(rec)!r}")


def export_json(records: Iterable, path: str) -> int:
    """Write ``records`` as a single JSON array. Returns the number of rows."""
    data = [_to_dict(r) for r in records]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)
    return len(data)


def export_ndjson(records: Iterable, path: str) -> int:
    """Write ``records`` as newline-delimited JSON. Returns the number of rows."""
    count = 0
    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(_to_dict(r), default=str))
            fh.write("\n")
            count += 1
    return count
