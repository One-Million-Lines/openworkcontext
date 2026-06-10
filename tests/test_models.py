from owce import models


def test_ids_are_prefixed_and_unique():
    a = models.WorkObject()
    b = models.WorkObject()
    assert a.id.startswith("obj_") and b.id.startswith("obj_")
    assert a.id != b.id


def test_defaults_are_independent_dicts():
    a = models.Entity()
    b = models.Entity()
    a.metadata["x"] = 1
    assert "x" not in b.metadata


def test_all_models_listed():
    names = {cls.__name__ for cls in models.ALL_MODELS}
    assert {"WorkObject", "Entity", "MemoryItem", "Permission"} <= names
