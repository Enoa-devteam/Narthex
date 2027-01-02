from zim_pro.anchors import highlight
from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def grouped(other=""):
    html = f"""<table class="infobox">
    <tr><td colspan="2" class="infobox-subheader">Coastal district</td></tr>
    <tr><th>Area</th><td>120 km²</td></tr>
    <tr><th colspan="2">Central district</th></tr>
    <tr><th>Area</th><td>20 km²</td></tr>{other}</table>"""
    article = Article("Example", "Example", "text/html", html.encode())
    p = dict(n=1, edition=dict(uuid="x"), title="Example", path="Example", excerpt="")
    enrich(p, article)
    return dict(p, body=p["excerpt"]), article


def test_administrative_scope_and_locator():
    p, a = grouped()
    assert "Central district | Area | 20 km²" in p["body"]
    result = adjudicate("Area of Example?", [p], "searched")
    assert result["status"] == "partial"
    assert result["scope_review"] == ["distinct"]
    assert {c["qualifier"] for c in result["claims"]} == {"Coastal district", "Central district"}
    r = adjudicate("Area of Example in the Central district?", [p], "searched")
    assert r["status"] == "supported" and len(r["claims"]) == 1
    c = r["claims"][0]
    loc = next(f["locator"] for f in p["records"] if f["value"] == "20")
    assert c["value"] == "20" and loc["row"] == 4 and loc["scope_row"] == 3
    assert b"narthex-passage" in highlight(a, c["source_id"], c["fragment_id"])
    assert not adjudicate("Area of Example in the Outer district?", [p], "searched")["claims"]


def test_scope_cleared_at_layout_transition():
    p, _ = grouped(
        "<tr><th>X</th><th>Y</th><th>Z</th></tr>"
        '<tr><th colspan="2">Topography</th></tr><tr><th>Elevation</th><td>20 m</td></tr>'
    )
    assert not any(r["property"] == "elevation" and r.get("scope") for r in p["records"])


def test_scope_requires_sent_header():
    p, _ = grouped()
    p["body"] = p["body"].replace("Central district | ", "")
    assert not adjudicate("Area of Example in the Central district?", [p], "searched")["claims"]


def test_nested_partition_remains_distinct_from_parent():
    from zim_pro.geography import measurements
    from zim_pro.measurements import condition_matches
    from zim_pro.table_scope import qualify

    facts = measurements("Area", "20 km² North: 8 km², South: 12 km²", "Example", dict(table=1))
    for f in facts:
        f["_heading"] = ("Central district", 3)
    qualify(facts)
    for suffix, expect in (("", "20"), (" in North", "8"), (" in South", "12")):
        q = "Area of Example in the Central district" + suffix + "?"
        assert [r["value"] for r in facts if condition_matches(q, r)] == [expect]
    assert facts[1]["qualifier"] == "Central district / North"
    assert not any(
        condition_matches("Area of Example in Outer district in North?", r) for r in facts
    )


def test_vertical_reference_binds_only_to_elevation():
    from zim_pro.geography import measurements
    from zim_pro.measurements import condition_matches

    for raw in ["42 m above NHN", "42 m above NN", "42 m (AA) (138 ft)"]:
        fact = measurements("Elevation", raw, "Example", {})[0]
        assert fact["qualifier"] in raw and fact["qualifier"]
        if "(AA)" in raw:
            assert fact["qualifier"] == "AA" and condition_matches("Elevation (AA)?", fact)
        assert condition_matches("Elevation of Example?", fact)
        assert not condition_matches("Elevation above HN?", fact)
        assert not measurements("Average depth", raw, "Example", {})
    assert not measurements("Elevation", "42 m (AA) NAVD 88", "Example", {})
    assert not measurements("Elevation", "42 m (OTHER) (138 ft)", "Example", {})
