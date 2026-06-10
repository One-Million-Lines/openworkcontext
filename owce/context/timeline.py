"""Timeline service: time-ordered events for an entity or whole tenant."""

from __future__ import annotations

from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.base import MetadataStorage


class TimelineService:
    """Return :class:`TimelineEvent` records ordered by ``start_time``."""

    def __init__(self, storage: MetadataStorage, policy: PermissionPolicy) -> None:
        self.storage = storage
        self.policy = policy

    def for_entity(self, identity: Identity, entity_id: str, limit: int = 50) -> list:
        """Return timeline events that reference ``entity_id``."""
        records = self.storage.query(
            "timelineevent",
            filters={
                "tenant_id": identity.tenant_id,
                "related_entities__contains": entity_id,
            },
            order_by="-start_time",
            limit=limit,
        )
        return self.policy.filter_records(identity, records)

    def recent(self, identity: Identity, limit: int = 50) -> list:
        """Return the most recent timeline events for the caller's tenant."""
        records = self.storage.query(
            "timelineevent",
            filters={"tenant_id": identity.tenant_id},
            order_by="-start_time",
            limit=limit,
        )
        return self.policy.filter_records(identity, records)
