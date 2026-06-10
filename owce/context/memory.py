"""Memory service: stable, extracted context items."""

from __future__ import annotations

from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.base import MetadataStorage


class MemoryService:
    """Read and write :class:`MemoryItem` records."""

    def __init__(self, storage: MetadataStorage, policy: PermissionPolicy) -> None:
        self.storage = storage
        self.policy = policy

    def for_subject(self, identity: Identity, entity_id: str, limit: int = 50) -> list:
        """Return memory items whose ``subject_entity_id`` matches ``entity_id``."""
        records = self.storage.query(
            "memoryitem",
            filters={
                "tenant_id": identity.tenant_id,
                "subject_entity_id": entity_id,
            },
            order_by="-last_verified_at",
            limit=limit,
        )
        return self.policy.filter_records(identity, records)

    def remember(self, item) -> None:
        """Persist a :class:`MemoryItem`. Bypasses permission checks by design."""
        self.storage.upsert("memoryitem", item)
