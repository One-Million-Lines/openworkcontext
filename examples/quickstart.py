"""Quickstart example.

Run with::

    python examples/quickstart.py

It:

1. Spins up an Engine using only in-memory backends.
2. Submits a few webhook events.
3. Adds an Entity and registers keyword extraction for it.
4. Runs the ingestion pipeline.
5. Performs a keyword and a semantic search.
"""

from owce import Engine
from owce.connectors import WebhookConnector
from owce.models import Entity
from owce.permissions.policy import Identity


def main() -> None:
    engine = Engine()

    tenant = "demo"
    identity = Identity(user_id="alice", tenant_id=tenant)

    # Register a known entity (a project) so keywords can be linked to it.
    project = Entity(tenant_id=tenant, type="project", name="Odoo migration")
    engine.storage.upsert("entity", project)
    engine.register_entity_keywords({"odoo": project.id, "odoo migration": project.id})

    # Wire a webhook connector and push a few events.
    hook = WebhookConnector(tenant_id=tenant, source_account_id="acct-1")
    engine.connectors.append(hook)

    hook.deliver("msg-1", {
        "title": "Project update",
        "content": "The Odoo migration is on track. Invoices still go to the accounting mailbox.",
    })
    hook.deliver("msg-2", {
        "title": "Meeting notes",
        "content": "Discussed legacy ERP cutover. No mention of finance.",
    })

    stats = engine.run()
    print("ingestion:", stats)

    print("\nKeyword search 'odoo':")
    for hit in engine.search.keyword(identity, "odoo"):
        print(" -", hit.title, "::", hit.summary)

    print("\nSemantic search 'invoice mailbox':")
    for hit in engine.search.semantic(identity, "invoice mailbox", top_k=5):
        print(f" - [{hit.score:+.3f}] {hit.title} :: {hit.summary}")

    view = engine.entities.get(identity, project.id)
    print("\nEntity view for project:")
    print(" name:", view.entity.name)
    print(" related objects:", [r.title for r in view.related_objects])


if __name__ == "__main__":
    main()
