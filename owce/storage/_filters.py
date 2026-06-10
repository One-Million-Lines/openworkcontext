"""Shared in-Python filter evaluator used by simple backends.

Backends that can push filters into their query language should do so;
this helper exists for the in-memory store, the SQLite store fallback,
and is also useful for tests of custom backends.
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any


def _as_dict(record: Any) -> dict[str, Any]:
    """Normalise a record (dataclass or dict) to a flat dict."""
    if is_dataclass(record):
        return asdict(record)
    if isinstance(record, dict):
        return record
    raise TypeError(f"Cannot filter record of type {type(record)!r}")


def _match_one(record_dict: dict[str, Any], key: str, expected: Any) -> bool:
    """Evaluate one ``field[__op]`` clause against ``record_dict``."""
    if "__" in key:
        field, op = key.split("__", 1)
    else:
        field, op = key, "eq"

    actual = record_dict.get(field)

    if op == "eq":
        return actual == expected
    if op == "ne":
        return actual != expected
    if op == "in":
        return actual in expected
    if op == "contains":
        if actual is None:
            return False
        return expected in actual
    if op == "gte":
        return actual is not None and actual >= expected
    if op == "lte":
        return actual is not None and actual <= expected
    if op == "gt":
        return actual is not None and actual > expected
    if op == "lt":
        return actual is not None and actual < expected
    raise ValueError(f"Unsupported filter operator: {op!r}")


def match(record: Any, filters: dict[str, Any] | None) -> bool:
    """Return ``True`` if ``record`` matches every clause in ``filters``."""
    if not filters:
        return True
    d = _as_dict(record)
    return all(_match_one(d, k, v) for k, v in filters.items())


def sort_records(records: list[Any], order_by: str | None) -> list[Any]:
    """Sort records by a single field; prefix with ``-`` for descending order."""
    if not order_by:
        return records
    reverse = order_by.startswith("-")
    field = order_by.lstrip("-")
    return sorted(
        records,
        key=lambda r: (_as_dict(r).get(field) is None, _as_dict(r).get(field)),
        reverse=reverse,
    )
