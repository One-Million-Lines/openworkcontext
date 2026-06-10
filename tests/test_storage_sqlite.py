import pytest

from owce.models import WorkObject
from owce.storage.sqlite import SQLiteStorage


@pytest.fixture
def store() -> SQLiteStorage:
    s = SQLiteStorage(path=":memory:", model_registry={"workobject": WorkObject})
    s.initialize()
    yield s
    s.close()


def test_roundtrip_returns_dataclass(store):
    obj = WorkObject(tenant_id="t", title="X")
    store.upsert("workobject", obj)
    got = store.get("workobject", obj.id)
    assert isinstance(got, WorkObject)
    assert got.title == "X"


def test_query_and_count(store):
    store.upsert("workobject", WorkObject(tenant_id="t", title="A"))
    store.upsert("workobject", WorkObject(tenant_id="t", title="B"))
    store.upsert("workobject", WorkObject(tenant_id="other", title="C"))
    assert store.count("workobject") == 3
    assert store.count("workobject", {"tenant_id": "t"}) == 2
    rs = store.query("workobject", filters={"tenant_id": "t"}, order_by="title")
    assert [r.title for r in rs] == ["A", "B"]


def test_idempotent_initialize(store):
    store.initialize()  # second call must not raise
    store.upsert("workobject", WorkObject(tenant_id="t"))
