import pytest
from benchmarks.adjudication import reconcile
from benchmarks.bank import challenges, load, replay_conflicts, validate412
from benchmarks.challenge import passed


def test_frozen_ninth():
    rows = load("acceptance412")
    ledger = replay_conflicts("acceptance412", rows)
    with pytest.raises(ValueError, match="Overlap"):
        validate412([dict(rows[0], entity=load("acceptance411")[0]["entity"]), *rows[1:]], ledger)
    assert len(challenges()) == 3
    assert not passed(challenges()[0], {"verification": {"clarification": True}}, "archive")


def test_reconcile():
    data = dict(fingerprint="a", revision="rev", items=[dict(case="A", claims=[])])

    def record(name, answer="pass"):
        return dict(
            fingerprint="a", reviewer=name, decisions=[dict(answer=answer, claims=[], uncited=0)]
        )

    a = record("Alice")
    b = record("Bob", "fail")
    with pytest.raises(ValueError):
        reconcile(data, a, record(" ALICE "))
    assert reconcile(data, a, record("Bob"))["final"]["passed"] == ["A"]
    assert reconcile(data, a, b)["final"] is None
    resolution = dict(
        fingerprint="a",
        pair_id=reconcile(data, a, b)["pair_id"],
        reviewer="C",
        choices={"1": dict(side="right", reason="Missing source")},
    )
    assert reconcile(data, a, b, resolution)["final"]["failed"] == ["A"]
    with pytest.raises(ValueError):
        reconcile(data, b, a, resolution)
    for patch in (dict(fingerprint="b"), dict(choices={}), dict(reviewer="bob")):
        with pytest.raises(ValueError):
            reconcile(data, a, b, dict(resolution, **patch))
