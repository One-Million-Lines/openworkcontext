"""Entity service: fetch entities and their recent context."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from owce.permissions.policy import Identity, PermissionPolicy
from owce.storage.base import MetadataStorage


@dataclass
class EntityView:
    """Aggregated read view returned by :class:`EntityService`."""

    entity: Any
    related_objects: list[Any] = field(default_factory=list)
    recent_activity: list[Any] = field(default_factory=list)
    timeline: list[Any] = field(default_factory=list)


class EntityService:
    """Aggregate everything we know about a single entity."""

    def __init__(self, storage: MetadataStorage, policy: PermissionPolicy) -> None:
        self.storage = storage
        self.policy = policy

    def get(self, identity: Identity, entity_id: str, limit: int = 20) -> EntityView | None:
        """Return an :class:`EntityView` or ``None`` if the entity does not exist."""
        entity = self.storage.get("entity", entity_id)
        if entity is None:
            return None

        related = self.storage.query(
            "workobject",
            filters={"tenant_id": identity.tenant_id, "entities__contains": entity_id},
            limit=limit,
            order_by="-updated_at",
        )
        activity = self.storage.query(
            "activity",
            filters={"tenant_id": identity.tenant_id, "actor_entity_id": entity_id},
            limit=limit,
            order_by="-timestamp",
        )
        timeline = self.storage.query(
            "timelineevent",
            filters={"tenant_id": identity.tenant_id, "related_entities__contains": entity_id},
            limit=limit,
            order_by="-start_time",
        )

        return EntityView(
            entity=entity,
            related_objects=self.policy.filter_records(identity, related),
            recent_activity=self.policy.filter_records(identity, activity),
            timeline=self.policy.filter_records(identity, timeline),
        )
