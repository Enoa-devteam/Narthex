import pytest
from benchmarks.bank import load, protocol_for, replay_conflicts, validate410
from benchmarks.review import vector_flags


def test_seventh_bank_is_independent():
    cases = load("acceptance410")
    ledger = replay_conflicts("acceptance410", cases)
    assert len(ledger) == 10
    for suffix in ("", "45", "46", "47", "48", "49"):
        sample = load("acceptance" + suffix)[0]
        with pytest.raises(ValueError, match="Overlap"):
            validate410([dict(cases[0], entity=sample["entity"]), *cases[1:]], ledger)
    ledger[0]["text"] += "!"
    with pytest.raises(ValueError, match="changed"):
        validate410(cases, ledger)


def test_require_retrieval_protocol():
    p = protocol_for("acceptance410")
    c = load("acceptance410")[0]
    data = dict(
        encoder=p["encoder"]["onnx_sha256"],
        version=p["encoder"]["version"],
        books=[dict(book=p["archives"]["zh"]["book"], state="ok", hits=[dict(path="x")])],
    )
    row = dict(trace=dict(vectors=data))
    assert not vector_flags(c, row, p)
    data["policy"] = "adaptive"
    assert vector_flags(c, row, p)
    data["policy"] = "always"
    data["version"] = "old"
    assert vector_flags(c, row, p)
