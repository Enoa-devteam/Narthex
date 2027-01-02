from zim_pro.anchors import highlight
from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def sample(extra=""):
    html = (
        "".join(
            f"<h2>{v}</h2><table><tr><th>Formula</th><td>{f}</td></tr></table>"
            for v, f in [("First-generation Sample", "NaCl"), ("Second-generation Sample", "KCl")]
        )
        + extra
    )
    article = Article("Sample", "Sample", "text/html", html.encode())
    page = dict(n=1, path="Sample", title="Sample", edition={"uuid": "v"}, excerpt="")
    enrich(page, article)
    return article, dict(page, body=page["excerpt"])


def test_page_alone_needs_clarification():
    _, page = sample()
    for q in ["Formula of Sample?", "Formula of first-generation and second-generation Sample?"]:
        result = adjudicate(q, [page], "searched")
        assert not result["claims"]
        assert "Second-generation Sample" in result["lines"][0]


def test_single_variant_requires_section_in_actual_input():
    article, page = sample()
    for q in ["Formula of second-generation Sample?", "第二代 Sample 的化学式？"]:
        result = adjudicate(q, [page], "searched")
        assert [c["value"] for c in result["claims"]] == ["KCl"]
        claim = result["claims"][0]
        assert "Second-generation" in claim["qualifier"]
        assert highlight(article, claim["source_id"], claim["fragment_id"])
        assert not adjudicate(q, [dict(page, body="Formula | KCl")], "searched")["claims"]


def test_unparsed_temperature_is_not_a_point_estimate():
    from zim_pro.variants import label_variants

    record = dict(
        property="melting_point", raw="120 to 140 °C", unit="", qualifier="", locator={"table": 1}
    )
    label_variants(
        Article("Sample", "Sample", "text/html", b""), [record], {1: ["First generation"]}
    )
    assert record.get("ambiguous_subject")


def test_shared_heading_cannot_choose_one_of_two_tables():
    _, page = sample("<table><tr><th>Formula</th><td>KBr</td></tr></table>")
    assert not adjudicate("Formula of second-generation Sample?", [page], "searched")["claims"]


def test_distinct_infobox_captions_even_without_sections():
    for label in ["<caption>Sample-{}</caption>", "<tr><th>Sample-{}</th></tr>"]:
        html = "".join(
            "<table>" + label.format(key) + f"<tr><th>Formula</th><td>{value}</td></tr></table>"
            for key, value in [("1B", "NaCl"), ("1C", "KCl")]
        )
        page = dict(n=1, path="Sample", title="Sample", edition={"uuid": "v"}, excerpt="")
        enrich(page, Article("Sample", "Sample", "text/html", html.encode()))
        page["body"] = page["excerpt"]
        assert not adjudicate("Formula of Sample?", [page], "searched")["claims"]
        verdict = adjudicate("Formula of Sample-1B?", [page], "searched")
        assert [f["value"] for f in verdict["claims"]] == ["NaCl"]
