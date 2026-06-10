import json

from owce.models import WorkObject
from owce.outputs.exporters import export_json, export_ndjson


def test_export_json(tmp_path):
    recs = [WorkObject(tenant_id="t", title="A"), WorkObject(tenant_id="t", title="B")]
    n = export_json(recs, tmp_path / "out.json")
    assert n == 2
    data = json.loads((tmp_path / "out.json").read_text())
    assert {r["title"] for r in data} == {"A", "B"}


def test_export_ndjson(tmp_path):
    recs = [WorkObject(tenant_id="t", title="A"), WorkObject(tenant_id="t", title="B")]
    n = export_ndjson(recs, tmp_path / "out.ndjson")
    assert n == 2
    lines = (tmp_path / "out.ndjson").read_text().strip().splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["title"] == "A"
