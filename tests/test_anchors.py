import pytest

from zim_pro.anchors import destinations, highlight
from zim_pro.evidence import digest
from zim_pro.fields import extract
from zim_pro.library.reader import Article, clean_tree


@pytest.mark.parametrize(
    ("html", "tag"),
    [
        ("<p>Gold atomic number is 79.</p>", "p"),
        ("<table><tr><th>Symbol</th><td>Au</td></tr></table>", "td"),
    ],
)
def test_exact_fragment_or_no_match(html, tag):
    a = Article("Gold", "Gold", "text/html", ("<h2>Info</h2>" + html).encode())
    rec = extract(a)[0][0]
    key = digest(["page", rec["locator"], rec["quote"]])
    assert not highlight(a, "other", key)
    assert not highlight(a, "page", "missing")
    target = clean_tree(highlight(a, "page", key)).css("#narthex-passage")
    assert len(target) == 1 and target[0].tag == tag
    assert rec["value"] in target[0].text()


def test_attach_only_matching_fragments():
    entry = dict(
        n=4,
        source_id="page",
        identity=dict(language="eng", date="2025"),
        fragments=[dict(fragment_id="f", locator={"kind": "paragraph"})],
    )
    claim = dict(n=4, source_id="page", fragment_id="f")
    sources = [{"n": 4}]
    result = destinations(sources, [entry], dict(claims=[dict(claim, source_id="old"), claim]))
    assert result[4] == sources[0]["anchor"]
    assert len(result[4]["points"]) == 1


@pytest.mark.parametrize("legacy", [False, True])
def test_sentence_order_wins_over_translated_table_order(legacy):
    entry = dict(
        n=2,
        source_id="page",
        identity=dict(language="zho", date="2025"),
        fragments=[dict(fragment_id=k, locator={"kind": "cell"}) for k in ("a", "b")],
    )
    verdict = dict(
        claims=[
            dict(n=2, source_id="page", fragment_id=f, property=k)
            for f, k in [("a", "symbol"), ("b", "atomic_number")]
        ],
        lines=["金的原子序数为 79 [1][2]。", "金的化学符号为 Au [1][2]。"],
    )
    if not legacy:
        verdict["citation_order"] = ["b", "a"]
    points = destinations([], [entry], verdict)[2]["points"]
    assert [p["fragment"] for p in points] == ["b", "a"]
