"""Access-control policy used by every read service.

A small but explicit model is enough for most deployments:

* ``visibility = "public"`` – everyone can read.
* ``visibility = "tenant"`` – every member of the tenant can read.
* ``visibility = "private"`` – only owner / allowed_users / allowed_groups.

Callers identify themselves with an :class:`Identity` and the policy
returns a simple boolean. The same policy is used to filter result lists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from owce.models import Permission
from owce.storage.base import MetadataStorage


@dataclass
class Identity:
    """Caller identity used for permission checks.

    Set ``is_superuser=True`` only for internal/batch workers; never for
    LLM-driven flows.
    """

    user_id: str
    tenant_id: str
    groups: list[str] = field(default_factory=list)
    is_superuser: bool = False


class PermissionPolicy:
    """Default policy that reads :class:`Permission` records from storage."""

    def __init__(self, storage: MetadataStorage) -> None:
        self._storage = storage

    def can_read(self, identity: Identity, permission_ids: Iterable[str]) -> bool:
        """Return ``True`` iff the identity may read an object with these perms.

        With no permission ids attached an object is treated as
        ``tenant``-visible (a permissive default that matches the way most
        connectors initially populate data). Tighten with explicit
        permissions when you need stricter rules.
        """
        if identity.is_superuser:
            return True

        perm_ids = list(permission_ids)
        if not perm_ids:
            return True  # tenant-visible default; engine still enforces tenant_id.

        for pid in perm_ids:
            perm = self._storage.get("permission", pid)
            if perm is None:
                continue
            if isinstance(perm, dict):
                p = Permission(**{k: v for k, v in perm.items() if k in Permission.__dataclass_fields__})
            else:
                p = perm  # already a Permission dataclass
            if p.visibility == "public":
                return True
            if p.tenant_id and p.tenant_id != identity.tenant_id:
                continue
            if p.visibility == "tenant" and p.tenant_id == identity.tenant_id:
                return True
            if p.visibility == "private":
                if p.owner_id == identity.user_id:
                    return True
                if identity.user_id in p.allowed_users:
                    return True
                if any(g in p.allowed_groups for g in identity.groups):
                    return True
        return False

    def filter_records(self, identity: Identity, records: list) -> list:
        """Drop records the identity cannot read.

        Records may be dataclasses or dicts; in both cases the
        ``tenant_id`` and ``permissions`` fields are inspected.
        """
        out = []
        for rec in records:
            d = rec if isinstance(rec, dict) else rec.__dict__
            if d.get("tenant_id") and d.get("tenant_id") != identity.tenant_id and not identity.is_superuser:
                continue
            if self.can_read(identity, d.get("permissions") or []):
                out.append(rec)
        return out
