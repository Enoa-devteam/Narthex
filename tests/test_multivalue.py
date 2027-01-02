import pytest

from zim_pro.fields import enrich
from zim_pro.geography import measurements
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def test_adjacent_and_range():
    r = measurements("Area", "14,200,000 km 2 5,500,000 sq mi", "Place", {})[0]
    assert r["value"] == "14,200,000" and r["unit"] == "km²"
    assert r["raw"] in r["quote"]
    assert measurements("海拔", "−5至12米", "山", {})[0]["value"] == "−5至12"


@pytest.mark.parametrize(
    "s",
    [
        "3 km² 70 sq mi",
        "120 km² (12 sq mi)",
        "120 m 110 ft",
        "1 km² 2 km²",
        "20–10 km²",
        "2 km² (2011)",
        "20 km² North: 5 km²",
        "20 km² North: 5 km², North: 15 km²",
    ],
)
def test_decline(s):
    assert not measurements("Area", s, "Place", {})


def test_partition_and_total():
    raw = "20 km² North Bay: 9 km², South Bay: 11 km²"
    html = f'<table class="infobox"><tr><th>Area</th><td>{raw}</td></tr></table>'
    page = dict(n=1, title="Example", path="Example", excerpt="", edition=dict(uuid="1"))
    enrich(page, Article("Example", "Example", "text/html", html.encode()))
    page["body"] = page["excerpt"]
    for suffix, expected in [("", "20"), (" in North Bay", "9"), (" in South Bay", "11")]:
        r = adjudicate("Area of Example" + suffix + "?", [page], "searched")
        assert [c["value"] for c in r["claims"]] == [expected]
    assert not adjudicate("Area of Example in North Bay and South Bay?", [page], "searched")[
        "claims"
    ]
    assert not adjudicate("Area of Example in West Bay?", [page], "searched")["claims"]
    assert "North Bay: 9 km²" in page["body"]


@pytest.mark.parametrize(
    "raw", ["60 m (200 ft)", "2.9 m (9 ft 6 in)", "20米（66英尺） 第23", "20 m (66 ft) Ranked 23rd"]
)
def test_coarse_conversions_and_ranks(raw):
    assert measurements("Elevation", raw, "Example", {})[0]["quote"].endswith(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "60 m (210 ft)",
        "60 m (200.0 ft)",
        "2.9 m (9 ft 12 in)",
        "2.9 m (9 ft 1 in)",
        "2 ft (1 m 1 in)",
    ],
)
def test_conversion_limits(raw):
    assert not measurements("Elevation", raw, "Example", {})


def test_preserve_datum():
    from zim_pro.measurements import condition_matches

    r = measurements("Elevation", "20 ft (6.1 m) NAVD 88", "Example", {})[0]
    assert r["qualifier"] == "NAVD 88"
    assert condition_matches("Elevation NAVD 88", r)
    assert not condition_matches("Elevation NGVD 29", r)
    assert (
        measurements("Elevation", "20 m above sea level (HN) (66 ft)", "Example", {})[0][
            "qualifier"
        ]
        == "above sea level (HN)"
    )
    assert not measurements("Max. depth", "20 m (66 ft) NAVD 88", "Example", {})
