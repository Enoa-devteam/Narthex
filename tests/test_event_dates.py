import pytest

from zim_pro.entities import promote
from zim_pro.event_dates import attribute_years
from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


@pytest.mark.parametrize(
    ("q", "quote", "expected"),
    [
        ("成立于1973年，面积多少", "Alpha was established in 1973.", set()),
        ("1986年創建的公園", "Alpha was founded in 1986.", set()),
        ("发现于1898年", "An element discovered in 1898.", set()),
        ("1981年设计的产品在1995年的面积", "Sample was designed in 1981.", {"1995"}),
        ("成立于1973年", "Alpha was discovered in 1973.", None),
        ("成立于1973年", "Alpha was established in 1970 and expanded in 1973.", None),
        ("成立于1973年", "Alpha is a reserve. Beta was founded in 1973.", None),
        ("成立于1973年", "Alpha was established in 1973 and founded in 1972.", None),
        ("成立于1973年", "Alpha was not founded in 1973.", None),
        ("1991年和1992年的面积", "Alpha was founded in 1991.", None),
        ("Area in 1973", "Alpha was established in 1973.", {"1973"}),
    ],
)
def test_year_role(q, quote, expected):
    assert attribute_years(q, quote) == expected


def test_only_a_bound_event_removes_the_attribute_constraint():
    q = "记得是尼泊尔第一个国家公园，成立于1973年。请查英文名和面积。"
    html = (
        "<p>Example is the first national park of Nepal and was established in 1973.</p>"
        "<table class='infobox'><tr><th>Area</th><td>124 km²</td></tr></table>"
    )
    p = dict(n=1, edition=dict(uuid="x"), title="Example", path="Example", excerpt="")
    enrich(p, Article("Example", "Example", "text/html", html.encode()))
    promote(p, q)
    page = dict(p, body=p["excerpt"])
    assert [
        c["value"] for c in adjudicate(q, [page], "searched")["claims"] if c["property"] == "area"
    ] == ["124"]
    for prompt in (
        q.replace("1973", "1974"),
        q.replace("成立", "发现"),
        q.replace("面积", "1990年的面积"),
    ):
        assert not any(
            c["property"] == "area" for c in adjudicate(prompt, [page], "searched")["claims"]
        )


@pytest.mark.parametrize(
    "source",
    [
        "Alpha is near Beta, which was founded in 1973.",
        "Alpha is the oldest park and Beta was founded in 1973.",
        "甲公园附近的乙公园成立于1973年。",
        "Alpha is a reserve beside a park established in 1973.",
    ],
)
def test_event_is_about_another_subject(source):
    assert attribute_years("成立于1973年", source) is None
