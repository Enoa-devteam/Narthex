from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def check(body, question="What is the formula of Example?", title="Example"):
    page = dict(title=title, n=1, edition={"uuid": "v"}, path="x", excerpt="")
    enrich(page, Article("x", title, "text/html", body.encode()))
    return adjudicate(question, [dict(page, body=page["excerpt"])], "searched")


def test_comparison_columns_are_not_page_facts():
    primary = "<table><tr><th>Formula</th><td>NaCl</td></tr></table>"
    others = (
        "<table><tr><th>Name</th><td>Other</td><td>Another</td></tr>"
        "<tr><th>Formula</th><td>KCl</td><td>NaF</td></tr></table>"
    )
    assert [c["value"] for c in check(primary + others)["claims"]] == ["NaCl"]
    assert not check(others)["claims"]


def test_variants_not_misreported_as_measurements_of_one_subject():
    html = "".join(
        f"<h2>Variant {i}</h2><table><tr><th>Formula</th><td>{f}</td></tr></table>"
        for i, f in enumerate(["NaCl", "KCl"])
    )
    assert check(html)["status"] == "insufficient"


def test_group_can_be_part_of_a_full_title():
    html = "<table><tr><th>Formula</th><td>CH3</td></tr></table>"
    assert check(html, "Formula of Methyl group?", "Methyl group")["status"] == "supported"
    q = "Formula and group number of Methyl group?"
    assert check(html, q, "Methyl group")["missing"] == ["group"]
