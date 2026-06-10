from owce import Engine
from owce.connectors.webhook import WebhookConnector
from owce.models import Entity
from owce.permissions.policy import Identity


def test_engine_end_to_end():
    e = Engine()
    proj = Entity(tenant_id="t", type="project", name="Odoo")
    e.storage.upsert("entity", proj)
    e.register_entity_keywords({"odoo": proj.id})

    hook = WebhookConnector(tenant_id="t", source_account_id="a")
    e.connectors.append(hook)
    hook.deliver("m1", {"title": "Odoo update", "content": "First sentence. Second sentence."})

    stats = e.run()
    assert stats.fetched == 1 and stats.invalid == 0 and stats.duplicates == 0
    assert stats.stored >= 2  # workobject + source ref

    ident = Identity("u", "t")
    objs = e.storage.query("workobject", filters={"tenant_id": "t"})
    assert len(objs) == 1
    obj = objs[0]
    assert obj.summary == "First sentence."
    assert proj.id in obj.entities

    sem = e.search.semantic(ident, "Odoo update", top_k=3)
    assert sem and sem[0].object_id == obj.id
    e.close()
