"""Cheap structural validation for incoming ``RawEvent`` instances."""

from __future__ import annotations

from owce.envelope import RawEvent


class ValidationError(ValueError):
    """Raised when an event is structurally invalid."""


_REQUIRED_FIELDS = (
    "tenant_id",
    "source",
    "source_account_id",
    "source_object_type",
    "source_object_id",
)


def validate_event(event: RawEvent) -> None:
    """Raise :class:`ValidationError` if any required field is missing.

    The pipeline calls this before doing any heavier work so connectors
    fail fast on misconfiguration.
    """
    for field in _REQUIRED_FIELDS:
        value = getattr(event, field, None)
        if value is None or value == "":
            raise ValidationError(f"RawEvent missing required field: {field!r}")
    if event.operation not in {"created", "updated", "deleted", "upserted"}:
        raise ValidationError(f"RawEvent.operation invalid: {event.operation!r}")
