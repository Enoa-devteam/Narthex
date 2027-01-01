from zim_pro.ai import Source, build_messages
from zim_pro.coverage import Coverage
from zim_pro.guard import Review


def make():
    return Source(
        1,
        "library",
        "Neon",
        "Symbol | Ne",
        book="A",
        path="Neon",
        edition={"uuid": "a"},
        records=[
            dict(
                subject="Neon",
                property=k,
                quote=q,
                value=v,
                unit="",
                when="",
                locator=dict(kind="cell", table=1, row=i, column=2),
            )
            for i, (k, q, v) in enumerate(
                [("symbol", "Symbol | Ne", "Ne"), ("atomic_number", "Atomic number | 10", "10")], 1
            )
        ],
    )


def test_complete_only_selected_input_and_record_budget():
    q = "Symbol and atomic number of Neon?"
    s = make()
    trace = Review("passages")
    trace.search("A", "Neon", 1, 1, "fulltext", 1)
    build_messages(q, [], [s], trace=trace)
    assert "Atomic number | 10" in s.sent
    assert len(trace.data["field_followup"]) == 1
    event = trace.data["field_followup"][0]
    assert event["added"] == ["atomic_number"] and event["book"] == "A"
    assert len(s.sent) <= event["budget_chars"]
    assert trace.decide(q, "", Coverage(q))["status"] == "supported"
    s.excerpt = s.sent
    trace = Review("passages")
    build_messages(q, [], [s], trace=trace)
    assert "field_followup" not in trace.data


def test_no_unbounded_retry_or_foreign_subject():
    q = "Symbol and atomic number of Neon?"
    for updates in [dict(subject="Silver"), dict(quote="x" * 650), dict(quote="</source>")]:
        s = make()
        s.records[1].update(updates)
        review = Review("passages")
        review.search("A", "Neon", 1, 1, "fulltext", 1)
        build_messages(q, [], [s], trace=review)
        assert s.sent == "Symbol | Ne"
        assert review.decide(q, "", Coverage(q))["missing"] == ["atomic_number"]
        assert "field_followup" not in review.data
