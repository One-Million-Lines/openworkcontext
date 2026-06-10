import pytest

from owce.envelope import RawEvent
from owce.ingestion.deduplication import Deduplicator
from owce.ingestion.queue import InMemoryQueue
from owce.ingestion.validation import ValidationError, validate_event


def _evt(**kw):
    base = dict(tenant_id="t", source="s", source_account_id="a",
                source_object_type="x", source_object_id="1")
    base.update(kw)
    return RawEvent(**base)


def test_validation_passes_complete_event():
    validate_event(_evt())


@pytest.mark.parametrize("missing", ["tenant_id", "source", "source_account_id", "source_object_type", "source_object_id"])
def test_validation_fails_missing_field(missing):
    e = _evt(**{missing: ""})
    with pytest.raises(ValidationError):
        validate_event(e)


def test_validation_rejects_bad_operation():
    with pytest.raises(ValidationError):
        validate_event(_evt(operation="weird"))


def test_dedup_remembers_fingerprint():
    d = Deduplicator()
    e = _evt()
    assert d.seen(e) is False
    assert d.seen(e) is True
    d.reset()
    assert d.seen(e) is False


def test_queue_fifo_and_drain():
    q = InMemoryQueue()
    q.put(_evt(source_object_id="1"))
    q.put(_evt(source_object_id="2"))
    drained = list(q.drain())
    assert [e.source_object_id for e in drained] == ["1", "2"]
    assert len(q) == 0


def test_pipeline_counters(engine):
    engine.ingestion.queue.put(_evt(source_object_id="ok"))
    engine.ingestion.queue.put(_evt(source_object_id=""))  # invalid
    engine.ingestion.queue.put(_evt(source_object_id="ok"))  # duplicate
    stats = engine.ingestion.run()
    assert stats.fetched == 3
    assert stats.invalid == 1
    assert stats.duplicates == 1
    assert stats.stored >= 1
