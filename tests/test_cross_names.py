import pytest

from zim_pro.entities import promote
from zim_pro.fields import enrich
from zim_pro.intent import NAMES, matches
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def make_page(body, question):
    contents = body + "<table><tr><th>Symbol</th><td>X</td></tr></table>"
    page = dict(title="Example", path="sample", edition={"uuid": "v"}, excerpt="", n=1)
    enrich(page, Article("sample", "Example", "text/html", contents.encode()))
    promote(page, question)
    return dict(page, body=page["excerpt"])


@pytest.mark.parametrize("sep", ["<br>", "<br/>", "</li><li>", "；"])
def test_alias_boundaries_are_not_lost(sep):
    html = (
        f"<table><tr><td>Other names<ul><li>Old name{sep}Red <i>stone</i>"
        "</li></ul></td></tr></table>"
    )
    q = "请查“Red stone”的化学符号"
    page = make_page(html, q)
    result = adjudicate(q, [page], "searched")
    assert [c["property"] for c in result["claims"]] == ["name", "symbol"]
    for name in ("stone", "name Red", "Old name Red stone"):
        assert not adjudicate(q.replace("Red stone", name), [page], "searched")["claims"]
    page["body"] = "Symbol | X"
    assert not adjudicate(q, [page], "searched")["claims"]


def test_curated_names_are_not_measurements():
    assert len(NAMES) == len({group[2] for group in NAMES}) == 118
    for group in NAMES[-24:]:
        assert list(matches("请核实" + group[1] + "的原子序数"))[0][1] == group
    assert not adjudicate("请核实镅的原子序数", [], "searched")["claims"]


def test_explicit_translation_requires_local_relation():
    q = "请查“River stone”的化学符号"
    for label, expected in [("英文名：", True), ("类似于", False), ("不是英文名：", False)]:
        page = make_page(
            f"<p>Example（{label} River stone）是一种当地出产的矿物，在旧版的手册里有记载。</p>", q
        )
        assert bool(adjudicate(q, [page], "searched")["claims"]) == expected
