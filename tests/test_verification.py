import pytest

from zim_pro.verification import adjudicate, retrieval_state, validate


def page(n, prop, value, unit="", when="", qualifier=""):
    quote = f"{prop} | {value} {unit} {when} {qualifier}".strip()
    fact = dict(
        subject="Neon",
        property=prop,
        value=value,
        unit=unit,
        when=when,
        qualifier=qualifier,
        quote=quote,
        locator=dict(kind="cell", table=1, row=1, column=2),
    )
    return dict(
        n=n,
        title="Neon",
        path="Neon",
        edition=dict(uuid=f"u{n}", date="2025", language="eng"),
        body=quote,
        records=[fact],
    )


def test_neighbouring_number_forgery_and_source_count():
    p = page(1, "group", "6")
    c = dict(p["records"][0], n=1)
    assert validate([c], [p], 1)["valid"]
    for changes in [
        dict(subject="X"),
        dict(property="atomic_number"),
        dict(value="74"),
        dict(n=42),
        dict(source_id="forged"),
        dict(fragment_id="forged"),
        dict(locator={"row": 77}),
        dict(quote="not in this text"),
        dict(unit="kg"),
        dict(when="1987"),
        dict(qualifier="at sea level"),
    ]:
        assert not validate([dict(c, **changes)], [p])["valid"]
    assert not validate([c, c], [p], 2)["valid"]
    assert not validate([c], [dict(p, body="truncated")])["valid"]
    assert adjudicate("Neon atomic number?", [p], "searched")["status"] == "insufficient"


def test_conflict_has_both_dates_units_and_conditions():
    a = page(1, "density", "2", "g/cm³", "2024", "solid")
    b = page(2, "density", "3", "kg/m³", "2025", "gas")
    result = adjudicate("Density of Neon?", [a, b], "searched")
    assert result["status"] == "conflict" and result["independent_sources"] == 2
    assert "2024 solid" in result["lines"][0] and "g/cm³" in result["lines"][0]
    assert "2025 gas" in result["lines"][1] and "kg/m³" in result["lines"][1]
    exact = adjudicate("Density of Neon in 2024?", [a, b], "searched")
    assert len(exact["claims"]) == 1 and exact["status"] == "supported"


@pytest.mark.parametrize(
    ("attempts", "status"),
    [
        ([], "not_searched"),
        ([("fulltext", 0)], "no_hits"),
        ([("unreadable", 0)], "service_error"),
        ([("fulltext", 1), ("failed", 0)], "incomplete"),
        ([("fulltext", 1)], "searched"),
    ],
)
def test_search_outcomes(attempts, status):
    items = [dict(mode=m, hits=h) for m, h in attempts]
    assert retrieval_state(items) == status
    assert retrieval_state(items, capped=True) == "incomplete"
    assert retrieval_state(items, interrupted=True) == "incomplete"


def test_no_fabricated_meeting_or_unsupported_operation():
    unrelated = page(1, "date", "2025-08-07")
    for question in ("Neon 项目 NX-92741 会议日期？", "海底窃听行动叫什么？"):
        result = adjudicate(question, [unrelated], "searched")
        assert result["status"] == "insufficient" and not result["claims"]


def test_explicit_partial_and_untrusted_negative():
    p = page(1, "atomic_number", "10")
    result = adjudicate("Neon symbol and atomic number?", [p], "searched")
    assert result["status"] == "partial" and result["missing"] == ["symbol"]
    p["records"][0]["quote"] = p["body"] = "not atomic number 10"
    assert not adjudicate("Neon atomic number?", [p], "searched")["claims"]


def test_property_page_is_not_a_subject_even_if_named_in_question():
    generic = page(2, "symbol", "H")
    generic["title"] = generic["records"][0]["subject"] = "Chemical symbol"
    actual = page(1, "symbol", "W")
    actual["title"] = actual["records"][0]["subject"] = "Tungsten"
    result = adjudicate("What is the chemical symbol of tungsten?", [generic, actual], "searched")
    assert result["status"] == "supported" and len(result["claims"]) == 1
    assert result["claims"][0]["value"] == "W"
