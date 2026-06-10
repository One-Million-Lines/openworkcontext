from owce.models import Activity, Entity, MemoryItem, Relationship, TimelineEvent, WorkObject
from owce.permissions.policy import Identity


def test_search_keyword_and_semantic(engine):
    ident = Identity("u", "t")
    obj = WorkObject(tenant_id="t", title="Odoo migration", content="Invoices go to accounting")
    engine.storage.upsert("workobject", obj)
    # Manually push through enrichment so vector index has an entry.
    engine.enrichment.enrich(obj)

    kw = engine.search.keyword(ident, "odoo")
    assert any(h.object_id == obj.id for h in kw)

    sem = engine.search.semantic(ident, "invoices accounting", top_k=5)
    assert any(h.object_id == obj.id for h in sem)


def test_entity_view(engine):
    ident = Identity("u", "t")
    ent = Entity(tenant_id="t", type="project", name="P1")
    engine.storage.upsert("entity", ent)
    obj = WorkObject(tenant_id="t", title="x", entities=[ent.id])
    engine.storage.upsert("workobject", obj)
    act = Activity(tenant_id="t", type="msg", actor_entity_id=ent.id)
    engine.storage.upsert("activity", act)
    tev = TimelineEvent(tenant_id="t", title="kick-off", related_entities=[ent.id])
    engine.storage.upsert("timelineevent", tev)

    view = engine.entities.get(ident, ent.id)
    assert view.entity.id == ent.id
    assert any(r.id == obj.id for r in view.related_objects)
    assert any(a.id == act.id for a in view.recent_activity)
    assert any(t.id == tev.id for t in view.timeline)


def test_entity_missing(engine):
    assert engine.entities.get(Identity("u", "t"), "nope") is None


def test_timeline_recent(engine):
    ident = Identity("u", "t")
    for i in range(3):
        engine.storage.upsert("timelineevent", TimelineEvent(tenant_id="t", title=f"e{i}", start_time=float(i)))
    out = engine.timeline.recent(ident)
    assert len(out) == 3
    assert out[0].title == "e2"


def test_memory_remember_and_read(engine):
    ident = Identity("u", "t")
    ent = Entity(tenant_id="t", type="project", name="P")
    engine.storage.upsert("entity", ent)
    m = MemoryItem(tenant_id="t", subject_entity_id=ent.id, claim="X")
    engine.memory.remember(m)
    out = engine.memory.for_subject(ident, ent.id)
    assert any(i.id == m.id for i in out)


def test_graph_neighborhood(engine):
    ident = Identity("u", "t")
    a = Entity(tenant_id="t", name="A")
    b = Entity(tenant_id="t", name="B")
    engine.storage.upsert("entity", a)
    engine.storage.upsert("entity", b)
    rel = Relationship(tenant_id="t", from_id=a.id, to_id=b.id, type="knows")
    engine.storage.upsert("relationship", rel)

    nb = engine.graph.neighborhood(ident, a.id)
    assert nb.center_id == a.id
    node_ids = {n.id for n in nb.nodes}
    assert {a.id, b.id} <= node_ids
    assert len(nb.edges) == 1
