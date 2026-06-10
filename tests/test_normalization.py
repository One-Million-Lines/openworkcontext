from owce.envelope import RawEvent
from owce.models import WorkObject
from owce.normalization.registry import NormalizationRegistry, default_normalizer


def test_default_normalizer_produces_object_and_source_ref():
    e = RawEvent("t", "src", "a", "email", "1", raw_payload={"subject": "Hi", "body": "Hello"})
    out = default_normalizer(e)
    kinds = {type(r).__name__ for r in out}
    assert kinds == {"SourceReference", "WorkObject"}
    obj = [r for r in out if isinstance(r, WorkObject)][0]
    assert obj.title == "Hi"
    assert "Hello" in obj.content
    assert obj.source_refs and obj.source_refs[0].startswith("src_")


def test_registry_dispatches_to_specialised():
    reg = NormalizationRegistry()
    called = {}

    def custom(event):
        called["yes"] = True
        return [WorkObject(tenant_id=event.tenant_id, title="custom")]

    reg.register("crm", "deal", custom)
    out = reg.normalize(RawEvent("t", "crm", "a", "deal", "1"))
    assert called.get("yes") is True
    assert out[0].title == "custom"


def test_registry_fallback():
    reg = NormalizationRegistry()
    out = reg.normalize(RawEvent("t", "unknown", "a", "thing", "1"))
    assert any(isinstance(r, WorkObject) for r in out)
