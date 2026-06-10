from owce.envelope import RawEvent


def test_fingerprint_is_stable():
    e1 = RawEvent("t", "src", "acc", "email", "1")
    e2 = RawEvent("t", "src", "acc", "email", "1")
    assert e1.fingerprint() == e2.fingerprint()


def test_to_dict_round_trips():
    e = RawEvent("t", "src", "acc", "email", "1", raw_payload={"k": "v"})
    d = e.to_dict()
    assert d["tenant_id"] == "t"
    assert d["raw_payload"] == {"k": "v"}
