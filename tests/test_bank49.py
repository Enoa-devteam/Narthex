import pytest
from benchmarks.bank import load, protocol_for, replay_conflicts, validate49
from benchmarks.review import vector_flags


def test_freeze():
    cases = load("acceptance49")
    ledger = replay_conflicts("acceptance49", cases)
    assert len(ledger) == 10
    for previous in ("acceptance", "acceptance45", "acceptance46", "acceptance47", "acceptance48"):
        sample = load(previous)[0]
        with pytest.raises(ValueError, match="Overlap"):
            validate49([dict(cases[0], entity=sample["entity"]), *cases[1:]], ledger)
    ledger[0]["text"] += "!"
    with pytest.raises(ValueError, match="changed"):
        validate49(cases, ledger)


def test_vector_diagnostic():
    proto = protocol_for("acceptance49")
    case = load("acceptance49")[0]
    assert vector_flags(case, {}, proto)
    data = dict(
        encoder=proto["encoder"]["onnx_sha256"],
        books=[dict(book=proto["archives"]["zh"]["book"], state="ok", hits=[dict(path="item")])],
    )
    row = dict(trace=dict(vectors=data))
    assert not vector_flags(case, row, proto)
    data["books"][0]["state"] = "missing"
    assert vector_flags(case, row, proto)
    assert not vector_flags(load("acceptance49")[-1], {}, proto)


def test_matched_pair_rejects_fallback_and_contamination():
    from benchmarks.paired import validate_arm

    record = dict(book="one", state="ok", hits=[{"path": "a"}])
    trace = {"vectors": {"books": [record]}}
    validate_arm(trace, {"one"}, True)
    validate_arm({}, {"one"}, False)
    with pytest.raises(ValueError):
        validate_arm(trace, {"one"}, False)
    with pytest.raises(ValueError):
        validate_arm(trace, {"one", "two"}, True)
    record["hits"] = []
    with pytest.raises(ValueError):
        validate_arm(trace, {"one"}, True)
