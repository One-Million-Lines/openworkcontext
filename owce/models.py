"""Canonical work model.

This module defines the small set of dataclasses that every external
record is mapped to. Keeping this set deliberately small is the central
design idea of OWCE: do not model the system around applications, model
it around abstract work concepts.

All models share three traits:

* ``id`` is a stable identifier inside one tenant.
* ``tenant_id`` scopes the record to a single logical workspace.
* ``metadata`` is a free-form dictionary for connector-specific extras.

The model is intentionally implemented with the standard library
``dataclasses`` so the core has zero runtime dependencies.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


def _new_id(prefix: str) -> str:
    """Return a short, sortable, prefixed identifier.

    The prefix makes ids easy to read in logs (``obj_...``, ``entity_...``).
    """
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def _now() -> float:
    """Return the current UNIX timestamp as a float.

    Centralised so tests can monkeypatch a single function.
    """
    return time.time()


@dataclass
class SourceReference:
    """Pointer back to the original record in an external system.

    Every canonical object should carry at least one ``SourceReference`` so
    that downstream consumers can trace context back to the source of truth.
    """

    id: str = field(default_factory=lambda: _new_id("src"))
    tenant_id: str = ""
    source: str = ""                 # e.g. "google_workspace", "slack"
    source_account_id: str = ""      # external account / workspace id
    source_object_type: str = ""     # external type, e.g. "email"
    source_object_id: str = ""       # external primary key
    fetched_at: float = field(default_factory=_now)
    url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Permission:
    """Access control record.

    Permissions are evaluated by :mod:`owce.permissions` before any read
    request returns data. A missing permission means a record is invisible.
    """

    id: str = field(default_factory=lambda: _new_id("perm"))
    tenant_id: str = ""
    object_id: str = ""              # id of the protected canonical object
    visibility: str = "private"      # private | tenant | public
    allowed_users: list[str] = field(default_factory=list)
    allowed_groups: list[str] = field(default_factory=list)
    owner_id: str | None = None
    source_acl: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkObject:
    """Generic unit of work content (email, file, note, ticket, ...).

    The ``type`` field is the abstract type (``message``, ``document``,
    ``task`` ...). The ``subtype`` field keeps the original system-specific
    flavour (``email``, ``pdf``, ``jira_bug`` ...) without bloating the
    canonical taxonomy.
    """

    id: str = field(default_factory=lambda: _new_id("obj"))
    tenant_id: str = ""
    type: str = "object"
    subtype: str = ""
    title: str = ""
    content: str = ""
    summary: str = ""
    status: str = "active"
    created_at: float = field(default_factory=_now)
    updated_at: float = field(default_factory=_now)
    source_refs: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    collections: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Entity:
    """Person, company, project, topic ... anything you can name."""

    id: str = field(default_factory=lambda: _new_id("entity"))
    tenant_id: str = ""
    type: str = "entity"
    name: str = ""
    aliases: list[str] = field(default_factory=list)
    description: str = ""
    source_refs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Activity:
    """Something that happened at a point in time."""

    id: str = field(default_factory=lambda: _new_id("act"))
    tenant_id: str = ""
    type: str = "activity"
    actor_entity_id: str | None = None
    target_object_id: str | None = None
    timestamp: float = field(default_factory=_now)
    participants: list[str] = field(default_factory=list)
    source_refs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Relationship:
    """Directed link between two canonical records."""

    id: str = field(default_factory=lambda: _new_id("rel"))
    tenant_id: str = ""
    from_id: str = ""
    to_id: str = ""
    type: str = "related_to"
    confidence: float = 1.0
    source_refs: list[str] = field(default_factory=list)
    valid_from: float | None = None
    valid_until: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Collection:
    """A grouping container (folder, channel, project workspace, ...)."""

    id: str = field(default_factory=lambda: _new_id("collection"))
    tenant_id: str = ""
    type: str = "collection"
    name: str = ""
    parent_id: str | None = None
    source_refs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class TimelineEvent:
    """Time-based occurrence: meeting, deadline, milestone, status change."""

    id: str = field(default_factory=lambda: _new_id("time"))
    tenant_id: str = ""
    type: str = "event"
    title: str = ""
    start_time: float = field(default_factory=_now)
    end_time: float | None = None
    related_entities: list[str] = field(default_factory=list)
    related_objects: list[str] = field(default_factory=list)
    source_refs: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MemoryItem:
    """A stable, extracted piece of context.

    Memory items are *interpretations*, not raw data. They are the layer an
    agent or assistant should read to remember how the world works, e.g.
    *"Invoices go to the accounting mailbox until further notice."*
    """

    id: str = field(default_factory=lambda: _new_id("mem"))
    tenant_id: str = ""
    type: str = "fact"
    subject_entity_id: str | None = None
    claim: str = ""
    confidence: float = 1.0
    source_refs: list[str] = field(default_factory=list)
    valid_from: float | None = None
    valid_until: float | None = None
    last_verified_at: float = field(default_factory=_now)
    metadata: dict[str, Any] = field(default_factory=dict)


# Convenient tuple of all "stored" model classes so storage backends can
# enumerate or initialise tables / collections in a single place.
ALL_MODELS = (
    SourceReference,
    Permission,
    WorkObject,
    Entity,
    Activity,
    Relationship,
    Collection,
    TimelineEvent,
    MemoryItem,
)
