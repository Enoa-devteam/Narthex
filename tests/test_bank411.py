import pytest
from benchmarks.bank import load, replay_conflicts, validate411
from benchmarks.manual import score
from benchmarks.rebind import expected_claim
from benchmarks.uniqueness import audit


def test_independent_and_frozen():
    cases = load("acceptance411")
    conflicts = replay_conflicts("acceptance411", cases)
    for suffix in ("", "45", "46", "47", "48", "49", "410"):
        with pytest.raises(ValueError, match="Overlap"):
            validate411(
                [dict(cases[0], entity=load("acceptance" + suffix)[0]["entity"]), *cases[1:]],
                conflicts,
            )
    cases[0]["fields"]["max_depth"] = "500"
    with pytest.raises(ValueError, match="changed"):
        validate411(cases, conflicts)


def test_both_endpoints_required():
    case = load("acceptance411")[15]
    for value, expect in (("120", False), ("200", False), ("120–200", True)):
        assert expected_claim(case, "", dict(property="elevation", value=value, unit="m")) == expect


def test_preflight_missing_and_duplicate():
    c = dict(id="A", category="fuzzy", anchors=["Lake", "North"], sources=[["en", "First"]])
    a = dict(id="B", category="alias", alias="Delta", sources=[["en", "First"]])
    leads = [("First", "Lake in North, called Delta."), ("Second", "North Lake near Delta")]
    assert audit([c, a], leads) == {"A": ["First", "Second"]}
    assert audit([a], []) == {"B": []}


def test_manual_ruling_needs_note_and_cannot_erase_failure():
    data = dict(revision="r", fingerprint="f", items=[dict(case="x", claims=[])])
    decision = dict(uncited=0, answer="fail", claims=[], ruling="clarification")
    review = dict(reviewer="Reviewer", fingerprint="f", decisions=[decision])
    with pytest.raises(ValueError):
        score(data, review)
    decision["note"] = "Multiple leads"
    result = score(data, review)
    assert result["failed"] == ["x"] and result["rulings"][0]["ruling"] == "clarification"
    decision.update(answer="pass", ruling="defect")
    assert score(data, review)["failed"] == ["x"]
