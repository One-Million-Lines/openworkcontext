import pytest

from owce.models import WorkObject
from owce.storage.memory import MemoryStorage


@pytest.fixture
def store() -> MemoryStorage:
    s = MemoryStorage()
    s.initialize()
    return s


def test_upsert_and_get(store):
    obj = WorkObject(tenant_id="t", title="Hello")
    store.upsert("workobject", obj)
    got = store.get("workobject", obj.id)
    assert got.title == "Hello"
    # deep copy: mutating returned record does not change storage
    got.title = "Changed"
    assert store.get("workobject", obj.id).title == "Hello"


def test_query_filters(store):
    store.upsert("workobject", WorkObject(tenant_id="t", title="A"))
    store.upsert("workobject", WorkObject(tenant_id="other", title="B"))
    rs = store.query("workobject", filters={"tenant_id": "t"})
    assert len(rs) == 1 and rs[0].title == "A"


def test_query_contains_and_order(store):
    a = WorkObject(tenant_id="t", title="A", entities=["e1"])
    b = WorkObject(tenant_id="t", title="B", entities=["e2"])
    store.upsert("workobject", a)
    store.upsert("workobject", b)
    rs = store.query("workobject", filters={"entities__contains": "e1"})
    assert len(rs) == 1
    rs = store.query("workobject", order_by="-title")
    assert [r.title for r in rs] == ["B", "A"]


def test_delete_and_count(store):
    obj = WorkObject(tenant_id="t")
    store.upsert("workobject", obj)
    assert store.count("workobject") == 1
    store.delete("workobject", obj.id)
    assert store.count("workobject") == 0


def test_missing_id_rejected(store):
    with pytest.raises(ValueError):
        store.upsert("workobject", {})
