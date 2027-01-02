from zim_pro.coverage import Coverage
from zim_pro.fields import enrich
from zim_pro.guard import render
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def page(n, title, language, values):
    data = '<table class="infobox">'
    for scope, number in values:
        if scope:
            data += f'<tr><th colspan="2">{scope}</th></tr>'
        data += f"<tr><th>Area</th><td>{number} km²</td></tr>"
    p = dict(title=title, path=title, edition=dict(uuid=str(n), language=language), n=n, excerpt="")
    enrich(p, Article(title, title, "text/html", (data + "</table>").encode()))
    return dict(p, body=p["excerpt"])


def test_unknown_scope_cannot_support_equivalence():
    a = page(1, "甲地", "zh", [("", 10)])
    b = page(2, "Alpha", "en", [("Ceremonial county", 10)])
    q = "请核对中英文条目 甲地 和 Alpha 中的面积。"
    result = adjudicate(q, [a, b], "searched")
    assert result["status"] == "partial" and result["scope_review"] == ["unknown"]
    assert "未标明" in render(q, result, Coverage(q))
    assert len(result["claims"]) == 2


def test_distinct_and_contradiction():
    a = page(1, "Example", "en", [("Ceremonial county", 10), ("Non-metropolitan county", 9)])
    q = "Area of Example for the ceremonial county and non-metropolitan county?"
    result = adjudicate(q, [a], "searched")
    assert result["scope_review"] == ["distinct"] and result["status"] == "supported"
    assert {c["value"] for c in result["claims"]} == {"10", "9"}
    b = page(2, "Example", "en", [("Ceremonial county", 7)])
    result = adjudicate("Area of Example?", [a, b], "searched")
    assert result["status"] == "conflict" and result["scope_review"] == ["contradiction"]


def test_explicit_scope_cannot_use_unlabelled_comparison():
    a = page(1, "Example", "en", [("", 10)])
    b = page(2, "Example", "en", [("Ceremonial county", 8)])
    result = adjudicate("Area of Example for the ceremonial county?", [a, b], "searched")
    assert [c["value"] for c in result["claims"]] == ["8"]
