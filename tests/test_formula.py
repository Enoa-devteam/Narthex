import pytest

from zim_pro.fields import enrich, extract
from zim_pro.library.reader import Article
from zim_pro.verification import match_claim


@pytest.mark.parametrize(
    ("html", "value"),
    [
        ("<table><tr><th>分子式</th><td>H<sub>2</sub>O</td></tr></table>", "H2O"),
        ("<table><tr><th>Chemical formula</th><td>CuSO₄·5H₂O</td></tr></table>", "CuSO4·5H2O"),
        ("<p>Example has the molecular formula C<sub>2</sub>H<sub>6</sub>.</p>", "C2H6"),
        ("<p>Example的化学式为NaCl。</p>", "NaCl"),
    ],
)
def test_located_formula(html, value):
    a = Article("x", "Example", "text/html", html.encode())
    item = dict(excerpt="summary")
    enrich(item, a)
    fact = next(r for r in item["records"] if r["property"] == "formula")
    assert fact["value"] == value and fact["property"] == "formula"
    assert fact == extract(a)[0][0]
    page = dict(
        n=1, path=a.path, title=a.title, edition={"uuid": "x"}, body=item["excerpt"], records=[fact]
    )
    assert match_claim(dict(fact, n=1), [page])
    page["body"] = "summary"
    assert not match_claim(dict(fact, n=1), [page])


@pytest.mark.parametrize(
    "html",
    [
        "<p>Another chemical formula is NaCl.</p>",
        "<p>Example的分子式不是NaCl。</p>",
        "<table><tr><th>Molar mass</th><td>32</td></tr>"
        "<tr><th>Formula</th><td>not known</td></tr></table>",
    ],
)
def test_no_inferred_formula(html):
    assert not extract(Article("x", "Example", "text/html", html.encode()))[0]


def test_same_article_condensed_notation_is_not_a_second_measurement():
    table = "<table><tr><th>Chemical formula</th><td>CH4O</td></tr></table>"
    for phrase, expected in [("CH3OH", ["CH4O"]), ("CH3Cl", ["CH4O", "CH3Cl"])]:
        html = table + f"<p>Example has the chemical formula {phrase}.</p>"
        records, _ = extract(Article("x", "Example", "text/html", html.encode()))
        assert [fact["value"] for fact in records] == expected


@pytest.mark.parametrize("notation", ["CH≡CH", "CH = CH", "R2CH2", "CH - CH3", "CH+"])
def test_do_not_promote_incomplete_or_generic_expression(notation):
    html = f"<p>Example has the formula {notation}.</p>"
    assert not extract(Article("x", "Example", "text/html", html.encode()))[0]


def test_grouped_formula_composition_and_invalid_parentheses():
    from zim_pro.fields import atom_counts

    assert atom_counts("Ca(NO3)2") == atom_counts("CaN2O6")
    assert atom_counts("Al2(SO4)3") == atom_counts("Al2S3O12")
    assert atom_counts("C(CH3)4") != atom_counts("C4H12")
    assert atom_counts("C)O(") is None
    assert atom_counts("C((H)2)2") == atom_counts("CH4")


def test_labeled_formula_after_lead_preserves_table_location():
    html = (
        "<p>Example has formula Ca(NO3)2.</p>"
        "<table><tr><th>Formula</th><td>CaN2O6</td></tr></table>"
    )
    records, _ = extract(Article("x", "Example", "text/html", html.encode()))
    assert [(r["value"], r["locator"]["kind"]) for r in records] == [("CaN2O6", "cell")]
