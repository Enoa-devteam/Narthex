import pytest

from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def page(name, label, raw, lang="eng", kind="infobox"):
    html = f'<table class="{kind}"><tr><th>{label}</th><td>{raw}</td></tr></table>'
    n = 1 if lang == "eng" else 2
    p = dict(n=n, edition=dict(uuid=str(n), language=lang), title=name, path=name, excerpt="")
    enrich(p, Article(name, name, "text/html", html.encode()))
    return dict(p, body=p["excerpt"])


def test_bilingual():
    en = page("West Lake", "Elevation", "1,250 m (4,101 ft)")
    zh = page("西湖", "海拔", "1,250米（4,101英尺）", "zho")
    result = adjudicate("请分别核对中英文条目 西湖 和 West Lake 中的海拔", [en, zh], "searched")
    assert result["status"] == "supported"
    assert [(r["value"], r["unit"]) for r in result["claims"]] == [("1,250", "m")] * 2
    assert "1,250米" in zh["body"] and en["records"][0]["locator"]["column"] == 2


@pytest.mark.parametrize("raw", ["12 km", "2 km² and 5 km²", "2 km² (2020)", "2 m² (2 ft)", "1,2"])
def test_reject_bad_area(raw):
    assert not page("Valley", "Area", raw)["records"]


def test_field_boundary():
    p = page("Valley", "Surface area", "12 km 2 (4.6 sq mi)")
    assert p["records"][0]["unit"] == "km²"
    p = page("Valley", "Max. depth", "21 ft")
    assert adjudicate("Average depth of Valley?", [p], "searched")["status"] == "insufficient"
    assert not page("Valley", "Elevation", "20 m", kind="comparison")["records"]
    assert not page("Valley", "最高海拔", "20米")["records"]
    assert not page("Valley", "Atomic mass", "12 u")["records"] or all(
        f["property"] == "mass" for f in page("Valley", "Atomic mass", "12 u")["records"]
    )


@pytest.mark.parametrize(
    "value", ["120 km 2 (46 mi 2 )", "120平方公里（46平方英里）", "120 km² (46 sq mi) ( 21st )"]
)
def test_alternative_area_scales(value):
    p = page("Bay", "Area", value)
    assert p["records"][0]["unit"] == "km²" and value in p["body"]
    assert not page("Bay", "Area", "120 km² (80 km²)")["records"]
    assert not page("Bay", "Area", "120 km² North 80 km²")["records"]


def test_geographic_collectives():
    from zim_pro.intent import requested_fields

    assert requested_fields("Area of the Western Group of Islands?") == ["area"]
    assert requested_fields("Group of Neon?") == ["group"]
    assert page("Peak", "Elevation", "305 m (1,001 feet)")["records"][0]["value"] == "305"
