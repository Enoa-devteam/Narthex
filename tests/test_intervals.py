import pytest

from zim_pro.geography import measurements
from zim_pro.measurements import condition_matches
from zim_pro.table_scope import qualify


def measure(raw):
    return measurements("Elevation", raw, "Range", dict(table=1))


@pytest.mark.parametrize(
    "raw", ["100 m (330 ft) to 125 m (410 ft)", "100米 至 125米", "100 m–125 m"]
)
def test_range(raw):
    fact = measure(raw)[0]
    assert (fact["value"], fact["unit"]) == ("100–125", "m")
    assert fact["quote"] == "Elevation | " + raw


@pytest.mark.parametrize(
    "raw",
    [
        "125 m to 100 m",
        "100 m to 125 ft",
        "100 m to",
        "100 m to 100 m",
        "100 m to 125 m (700 ft)",
        "100 m (780 ft) to 125 m",
        "100 m above NN to 125 m above HN",
        "50 m (proposed)",
        "50 m (1991)",
        "50 m (2nd highest)",
        "50 m to 60 m to 70 m",
    ],
)
def test_bad_intervals(raw):
    assert not measure(raw)


def test_named_peak():
    raw = "1,973 m (6,473 ft) (Berchtesgaden Hochthron)"
    fact = measure(raw)[0]
    assert fact["qualifier"] == "Berchtesgaden Hochthron"
    assert condition_matches("Elevation of Range?", fact)
    assert condition_matches("Elevation of Range at Berchtesgaden Hochthron?", fact)
    assert not condition_matches("Elevation of Range at Another Peak?", fact)
    assert not condition_matches("Elevation of Range at Another Peak?", measure("100 m")[0])
    assert raw in fact["quote"]


def test_context():
    fact = measure("42 m above NN (East Peak)")[0]
    fact["_heading"] = ("Northern ridge", 1)
    qualify([fact])
    assert fact["qualifier"].endswith("East Peak / above NN")
    assert condition_matches("Elevation of Range on Northern ridge at East Peak above NN?", fact)
    assert not condition_matches("Elevation of Range at East Peak above HN?", fact)
    assert not condition_matches("Range elevation range?", fact)


def test_compared_titles_do_not_select_summits():
    fact = measure("320 m (1,050 ft) DE-NHN")[0]
    assert condition_matches("请核对中英文条目 山峰 和 Range 中的海拔", fact)
    assert condition_matches("描述中靠近威尼斯峰群，查出 Range 的海拔", fact)
    assert not condition_matches("Range 的东峰海拔", fact)
    assert not condition_matches("Range elevation DE-NHN?", measure("20 m")[0])
    assert fact["qualifier"] == "DE-NHN"
    assert not measurements("Area", "20 km² DE-NHN", "Range", {})


def test_chinese_area_rank():
    raw = "20 km 2 （7.7 sq mi）（第1）"
    assert measurements("面积", raw, "Region", {})[0]["value"] == "20"
    assert not measurements("面积", raw.replace("第1", "2024"), "Region", {})
