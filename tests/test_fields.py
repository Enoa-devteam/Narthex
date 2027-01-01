from zim_pro import fields
from zim_pro.library.reader import Article


def article(body):
    return Article("A/example", "Example", "text/html", body.encode())


def test_header_spans_measures_and_time():
    html = """<h2>Survey</h2><h3>Results</h3><table>
    <tr><th rowspan="2">Name</th><th colspan="3">Properties</th></tr>
    <tr><th>Year</th><th>Density (g/cm³)</th><th>Group</th></tr>
    <tr><td rowspan="2">X</td><td>2024</td><td>1.2</td><td>6</td></tr>
    <tr><td>2025</td><td>1.5</td><td>6</td></tr></table>"""
    records, level = fields.extract(article(html))
    assert level == "located"
    densities = [r for r in records if r["property"] == "density"]
    assert [(r["subject"], r["value"], r["when"]) for r in densities] == [
        ("X", "1.2", "2024"),
        ("X", "1.5", "2025"),
    ]
    assert densities[1]["locator"] == dict(
        kind="cell", table=1, row=4, column=3, subject_column=1, section=["Survey", "Results"]
    )
    assert densities[0]["unit"] == "g/cm³"


def test_split_infobox_and_neighbouring_digits():
    item = {"excerpt": "原文"}
    fields.enrich(
        item,
        article("""<table>
    <tr><th colspan="2">Title</th></tr>
    <tr><th>名稱·符號·序數</th><td>鎢·W·74</td></tr>
    <tr><th>族 · 週期 · 區</th><td>6 · 6 · d</td></tr>
    <tr><th>熔點</th><td>3695 K (3422 °C)</td></tr></table>"""),
    )
    records = {r["property"]: r for r in item["records"]}
    assert records["atomic_number"]["value"] == "74"
    assert records["atomic_number"]["original"] == "鎢·W·74"
    assert records["group"]["value"] == records["period"]["value"] == "6"
    assert records["melting_point"]["unit"] == "K"
    assert "序數 | 74" in item["excerpt"]


def test_paragraph_and_degraded_same_article(monkeypatch):
    page = article("<p>Example has atomic number 45. Its group 9 differs.</p>")
    records, _ = fields.extract(page)
    assert {r["property"]: r["value"] for r in records} == {"group": "9", "atomic_number": "45"}
    assert all(r["locator"]["paragraph"] == 1 for r in records)

    def broken(body):
        raise ValueError

    monkeypatch.setattr(fields, "clean_tree", broken)
    item = dict(path=page.path, excerpt="same version")
    fields.enrich(item, page)
    assert item == dict(path=page.path, excerpt="same version", records=[], precision="article")


def test_long_symbol_etymology_preserves_exact_cell_prefix_in_prompt():
    page = article('<table><tr><th>Symbol</th><td>"Xe": ' + "origin " * 50 + "</td></tr></table>")
    item = {"excerpt": "original"}
    fields.enrich(item, page)
    record = item["records"][0]
    assert record["value"] == "Xe" and record["quote"] in item["excerpt"]
    assert "origin" in record["original"] and "origin" not in record["quote"]


def test_tabular_subject_can_follow_the_property():
    page = article("""<table><tr><th>Z</th><th>Symbol</th><th>Name</th></tr>
    <tr><td>1</td><td>H</td><td>Hydrogen</td></tr>
    <tr><td>2</td><td>He</td><td>Helium</td></tr></table>""")
    item = dict(excerpt="summary")
    fields.enrich(item, page)
    assert [(r["subject"], r["value"]) for r in item["records"]] == [
        ("Hydrogen", "H"),
        ("Helium", "He"),
    ]
    assert item["excerpt"] == "summary"
