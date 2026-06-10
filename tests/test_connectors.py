import csv

from owce.connectors.csv_connector import CSVConnector
from owce.connectors.webhook import WebhookConnector


def test_csv_connector_emits_one_event_per_row(tmp_path):
    p = tmp_path / "in.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "title"])
        w.writeheader()
        w.writerow({"id": "1", "title": "Hello"})
        w.writerow({"id": "2", "title": "World"})
    c = CSVConnector("t", "acc", path=str(p), object_type="row")
    events = list(c.fetch())
    assert [e.source_object_id for e in events] == ["1", "2"]
    assert events[0].raw_payload["title"] == "Hello"
    assert events[0].source == "csv"


def test_webhook_connector_buffers_and_drains():
    h = WebhookConnector("t", "acc")
    h.deliver("1", {"k": "v"})
    h.deliver("2", {"k": "w"})
    out = list(h.fetch())
    assert [e.source_object_id for e in out] == ["1", "2"]
    assert list(h.fetch()) == []  # drained


def test_make_event_defaults():
    h = WebhookConnector("t", "acc")
    e = h.make_event("type", "id", {"a": 1})
    assert e.tenant_id == "t" and e.source == "webhook" and e.source_object_type == "type"
