from owce.storage.vector import InMemoryVectorIndex, _cosine


def test_cosine_basics():
    assert _cosine([1, 0], [1, 0]) == 1.0
    assert _cosine([1, 0], [0, 1]) == 0.0
    assert _cosine([0, 0], [1, 0]) == 0.0


def test_search_ranking():
    idx = InMemoryVectorIndex()
    idx.upsert("a", [1, 0, 0], {"tenant_id": "t"})
    idx.upsert("b", [0, 1, 0], {"tenant_id": "t"})
    idx.upsert("c", [0.9, 0.1, 0], {"tenant_id": "t"})
    res = idx.search([1, 0, 0], top_k=2)
    assert [r[0] for r in res] == ["a", "c"]


def test_search_filters():
    idx = InMemoryVectorIndex()
    idx.upsert("a", [1, 0], {"tenant_id": "t1"})
    idx.upsert("b", [1, 0], {"tenant_id": "t2"})
    res = idx.search([1, 0], top_k=10, filters={"tenant_id": "t1"})
    assert [r[0] for r in res] == ["a"]
