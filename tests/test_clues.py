from zim_pro.clues import consistent
from zim_pro.entities import promote
from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def test_distinct_matching_terms():
    q = "记得是无色、易燃的气体，化学符号是什么？"
    assert consistent(q, "A flammable, colorless gas used in lamps.", set())
    for lead in ["A flammable red gas.", "A colourless flammable liquid.", "An inert gas."]:
        assert not consistent(q, lead, set())
    assert not consistent("白色白色白色", "white mineral powder", set())
    assert not consistent("five carbon atoms in a ring", "a ring of four carbon atoms", set())


def test_grounded_cross_language_and_ambiguity():
    q = "我记得是白色晶体粉末，元素符号是什么？"

    def page(n, title):
        html = (
            f"<p>The {title} is a white crystalline powder used as a standard.</p>"
            "<table><tr><th>Symbol</th><td>Q</td></tr></table>"
        )
        p = dict(n=n, edition=dict(uuid="e"), title=title, path=title, excerpt="")
        enrich(p, Article(title, title, "text/html", html.encode()))
        promote(p, q)
        return dict(p, body=p["excerpt"])

    a, b = page(1, "First"), page(2, "Second")
    result = adjudicate(q, [a], "searched")
    assert [c["property"] for c in result["claims"]] == ["name", "symbol"]
    assert not adjudicate(q, [a, b], "searched")["claims"]
    a["body"] = "Symbol | Q"
    assert not adjudicate(q, [a], "searched")["claims"]


def test_distractor_mentioned_in_description_needs_own_proof():
    q = "I remember a dark green metal containing copper. Which symbol?"
    fact = dict(
        subject="Copper",
        property="symbol",
        value="Cu",
        quote="Symbol | Cu",
        locator=dict(kind="cell"),
    )
    a = dict(
        n=1, title="Copper", path="Cu", edition={"uuid": "x"}, body=fact["quote"], records=[fact]
    )
    assert not adjudicate(q, [a], "searched")["claims"]


def test_unrelated_negation_never_erases_or_reverses_the_naming_sentence():
    q = "I remember a bright yellow crystalline mineral. What symbol?"
    for modifier, ok in [("", True), ("not ", False)]:
        html = (
            f"<p>Sample is {modifier}a bright yellow crystalline mineral. It was never sold.</p>"
            "<table><tr><th>Symbol</th><td>Q</td></tr></table>"
        )
        p = dict(n=1, edition=dict(uuid="e"), title="Sample", path="Sample", excerpt="")
        enrich(p, Article("Sample", "Sample", "text/html", html.encode()))
        promote(p, q)
        result = adjudicate(q, [dict(p, body=p["excerpt"])], "searched")
        assert bool(result["claims"]) == ok


def test_description_and_family_require_both_bound_fragments_on_one_page():
    q = "记得是一种白色晶体粉末，属于卤素，元素符号是什么？"
    html = (
        "<p>Sample forms a white crystalline powder under standard conditions.</p>"
        "<table><tr><th>Group</th><td>Group 17 (halogens)</td></tr>"
        "<tr><th>Symbol</th><td>Q</td></tr></table>"
    )
    p = dict(n=1, edition=dict(uuid="e"), title="Sample", path="Sample", excerpt="")
    enrich(p, Article("Sample", "Sample", "text/html", html.encode()))
    promote(p, q)
    result = adjudicate(q, [dict(p, body=p["excerpt"])], "searched")
    assert [c["property"] for c in result["claims"]] == ["name", "family", "symbol"]
    assert len(set(result["citation_order"])) == 3
    assert result["independent_sources"] == 1
    for body in [p["excerpt"].replace("halogens", ""), "Group 17 (halogens)"]:
        assert not adjudicate(q, [dict(p, body=body)], "searched")["claims"]


def test_long_pronunciation_still_keeps_the_title_with_the_symbol():
    body = "<p>Sample (" + "pronunciation " * 5 + ") has symbol Q and atomic number 7.</p>"
    p = dict(n=1, edition=dict(uuid="e"), title="Sample", path="Sample", excerpt="")
    enrich(p, Article("Sample", "Sample", "text/html", body.encode()))
    result = adjudicate("Symbol of Sample?", [dict(p, body=p["excerpt"])], "searched")
    assert result["claims"][0]["value"] == "Q"
    assert any(
        r["property"] == "symbol" and not r["quote"].startswith("Sample") for r in p["records"]
    )


def test_event_year_in_intro_is_not_a_measurement_date():
    q = "I recall a bright yellow powder invented in 1984. What is its symbol?"
    html = (
        "<p>Sample is a bright yellow powder. It was invented in 1984. It is not soluble.</p>"
        "<table><tr><th>Symbol</th><td>Q</td></tr></table>"
    )
    p = dict(n=1, edition=dict(uuid="e"), title="Sample", path="Sample", excerpt="")
    enrich(p, Article("Sample", "Sample", "text/html", html.encode()))
    promote(p, q)
    page = dict(p, body=p["excerpt"])
    assert adjudicate(q, [page], "searched")["status"] == "supported"
    assert not adjudicate(q.replace("1984", "1985"), [page], "searched")["claims"]
    assert not adjudicate("Symbol of Sample in 1984?", [page], "searched")["claims"]
