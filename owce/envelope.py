"""Raw event envelope used between connectors and the ingestion pipeline.

A ``RawEvent`` is what a connector emits *before* normalization. It is the
contract every connector implementation must honour. Keep it boring and
serialisable so events can be passed through queues, sockets, or files
without losing meaning.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RawEvent:
    """A single record fetched from an external system.

    Parameters
    ----------
    tenant_id:
        Logical workspace the record belongs to.
    source:
        Stable connector name, e.g. ``"google_workspace"``.
    source_account_id:
        Identifier of the external account/workspace.
    source_object_type:
        External type name (``"email"``, ``"file"``, ``"deal"`` ...).
    source_object_id:
        External primary key, unique within ``source`` + ``source_account_id``.
    operation:
        ``"created"``, ``"updated"``, ``"deleted"`` or ``"upserted"``.
    raw_payload:
        The original payload from the source system, untouched.
    fetched_at:
        UNIX timestamp captured by the connector.
    url:
        Optional link back to the source record.
    metadata:
        Free-form extras (cursor, page, fetch job id ...).
    """

    tenant_id: str
    source: str
    source_account_id: str
    source_object_type: str
    source_object_id: str
    operation: str = "upserted"
    raw_payload: dict[str, Any] = field(default_factory=dict)
    fetched_at: float = field(default_factory=time.time)
    url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable string identifying this record across syncs.

        Used by deduplication to detect already-seen records without
        relying on connector-specific id schemes.
        """
        return f"{self.tenant_id}:{self.source}:{self.source_account_id}:{self.source_object_type}:{self.source_object_id}"

    def to_dict(self) -> dict[str, Any]:
        """Plain ``dict`` representation; useful for queues and logging."""
        return asdict(self)
