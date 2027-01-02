from threading import Event

from zim_pro.coverage import Coverage
from zim_pro.titles import probes


def test_user_title_precedes_planner_noise():
    noise = [(f"noise{i}", 1) for i in range(25)]
    for q in [
        "Molecular formula for Ethylcholine mustard?",
        "Chemical formula of Ethylcholine mustard?",
    ]:
        result = probes(q, noise)
        assert result[0] == "Ethylcholine mustard"
        assert len(result) <= 12
    assert probes("查中英文条目 甲烷 和 Natural gas 中列出的化学式。", [])[:2] == [
        "甲烷",
        "Natural gas",
    ]
    assert "Sample" in probes("What is the melting point of anhydrous Sample?", [])


def test_supplement_uses_scope_and_skips_duplicates_and_cancel():
    calls = []
    policy = Coverage("What is the chemical formula of Northern blue?")
    row = {"id": "only", "language": "eng"}
    cancel = Event()

    def find(ctx, books, queries, depth, hits, **kw):
        assert books == [row] and kw["deadline"] and depth <= 4
        calls.append(queries)
        hits[1] = dict(row=row, title="Northern blue")

    hits = {}
    for _ in range(2):
        policy.supplement(None, [row], [], hits, find, cancel, None)
    cancel.set()
    policy.supplement(None, [row], [], {}, find, cancel, None)
    assert len(calls) == 1 and calls[0][0][0] == "Northern blue"
    assert policy.attempts[0]["added"] == 1


def test_clues_form_one_bounded_retry():
    policy = Coverage(
        "I recall a reddish liquid containing silver with a yellow coating. Identify the formula."
    )
    calls = []

    def find(ctx, books, queries, depth, hits, **kw):
        calls.append(queries)

    policy.supplement(None, [dict(id="one", language="eng")], [], {}, find, Event(), None)
    assert len(calls) == 1 and 1 <= len(calls[0]) <= 4
    assert any("silver" in q for q, w in calls[0])
    assert all("identify" not in q for q, w in calls[0])


def test_bilingual_slots_are_not_consumed_by_a_component():
    policy = Coverage("请分别核实中英文条目 红玉 和 Red Jade 中列出的化学式。")

    def item(title, lang):
        return dict(title=title, row={"language": lang}, excerpt="Formula")

    partial = [item("玉", "zh"), item("Jade", "en")]
    complete = [item("红玉", "zh"), item("Red Jade", "en")]
    assert policy.prioritize(partial + complete, {})[:2] == complete
    policy.report(partial, None)
    assert policy.missing == ["zh", "en"]
