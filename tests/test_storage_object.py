
import pytest

from owce.storage.object_store import LocalObjectStore, MemoryObjectStore


@pytest.mark.parametrize("factory", [
    lambda tmp_path: MemoryObjectStore(),
    lambda tmp_path: LocalObjectStore(tmp_path),
])
def test_object_store_roundtrip(tmp_path, factory):
    s = factory(tmp_path)
    s.put("a/b.txt", b"hello")
    assert s.exists("a/b.txt")
    assert s.get("a/b.txt") == b"hello"
    assert "a/b.txt" in s.list_keys("a/")
    s.delete("a/b.txt")
    assert not s.exists("a/b.txt")
    assert s.get("missing") is None


def test_local_rejects_traversal(tmp_path):
    s = LocalObjectStore(tmp_path)
    with pytest.raises(ValueError):
        s.put("../escape.txt", b"x")
