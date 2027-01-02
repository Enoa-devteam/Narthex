import pytest

from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate, validate


def page(raw, title="Sample", lang="eng", n=1, label="Melting point"):
    html = f"<table><tr><th>{label}</th><td>{raw}</td></tr></table>"
    p = dict(n=n, title=title, path=title, edition={"uuid": str(n), "language": lang}, excerpt="")
    enrich(p, Article(title, title, "text/html", html.encode()))
    return dict(p, body=p["excerpt"])


def test_interval_keeps_both_limits_and_decomposition():
    p = page("143.5 to 148.5 °C (290.3 to 299.3 °F; 416.6 to 421.6 K) (decomposition)")
    result = adjudicate("Melting point of Sample?", [p], "searched")
    (c,) = result["claims"]
    assert (c["value"], c["unit"], c["qualifier"]) == ("143.5 to 148.5", "°C", "decomposition")
    assert not validate([dict(c, value="143.5")], [p])["valid"]
    assert not validate([dict(c, unit="K")], [p])["valid"]
    assert not validate([dict(c, qualifier="")], [p])["valid"]


@pytest.mark.parametrize(
    "raw", ["42", "42 kg", "42 °C/kg", "42 °C or 27 °C", "42 °C ± 5", "42 °C (unconfirmed)"]
)
def test_unresolved_units_and_conditions(raw):
    assert not adjudicate("Melting point of Sample?", [page(raw)], "searched")["claims"]


def test_conditions_filter_without_truncating_source():
    p = page("247 °C (477 °F; 520 K) (anhydrous) 37.7 °C (dihydrate)")
    for condition, value in [("anhydrous", "247"), ("dihydrate", "37.7")]:
        result = adjudicate(f"Melting point of {condition} Sample?", [p], "searched")
        (c,) = result["claims"]
        assert (c["value"], c["qualifier"]) == (value, condition)
        assert validate([c], [p])["valid"]
    assert not adjudicate("Melting point of pentahydrate Sample?", [p], "searched")["claims"]


def test_pressure_cannot_be_borrowed_or_partially_matched():
    p = page("32 °C (at 110 kPa)")
    for pressure, expected in [("110", True), ("10", False)]:
        q = f"Melting point of Sample at {pressure} kPa?"
        assert bool(adjudicate(q, [p], "searched")["claims"]) == expected
    assert not adjudicate("Density of Sample?", [page("4 kg", label="Density")], "searched")[
        "claims"
    ]


def test_dual_titles_are_separately_required_and_attributed():
    a = page("C3H6", "样品", "zho", 1, "化学式")
    b = page("C3H6", label="Formula", n=2)
    q = "请分别核实中英文条目 样品 和 Sample 中列出的化学式。"
    assert adjudicate(q, [a, b], "searched")["status"] == "supported"
    assert adjudicate(q, [a], "searched")["status"] == "partial"
    other = page("CH4", label="Formula", n=2)
    assert adjudicate(q, [a, other], "searched")["status"] == "conflict"
    assert not adjudicate(q, [dict(a, title="外部"), dict(b, title="Other")], "searched")["claims"]


def test_reaction_products_are_not_parent_formulas():
    html = (
        "<table><tr><th>Formula</th><td>H2O</td></tr></table>"
        "<p>Sample can be converted to another compound with the formula NaCl.</p>"
    )
    p = dict(n=1, title="Sample", path="Sample", edition={"uuid": "v"}, excerpt="")
    enrich(p, Article("Sample", "Sample", "text/html", html.encode()))
    result = adjudicate("Formula of Sample?", [dict(p, body=p["excerpt"])], "searched")
    assert [c["value"] for c in result["claims"]] == ["H2O"]


def test_single_element_formula_requires_exact_table_value():
    for raw in ["C", "Pd"]:
        p = page(raw, label="Chemical formula")
        assert adjudicate("Formula of Sample?", [p], "searched")["claims"][0]["value"] == raw
    for raw in ["Xx", "C or O"]:
        p = page(raw, label="Formula")
        assert not adjudicate("Formula of Sample?", [p], "searched")["claims"]
