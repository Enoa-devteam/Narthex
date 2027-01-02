import pytest

from zim_pro.clues import consistent
from zim_pro.entities import STOP
from zim_pro.relations import related


@pytest.mark.parametrize(
    ("query", "good", "bad"),
    [
        ("largest lake", "first-largest lake", "21st-largest lake"),
        ("2nd largest lake", "second-largest lake", "largest lake"),
        ("north of Lake Min", "north of the Lake Min", "Lake Min north of Lake Wu"),
        ("位于Delta以西的湖泊", "west of Delta", "east of Delta"),
        (
            "between Red Hill and Blue Hill",
            "between Blue Hill and Red Hill",
            "near Red Hill, between Gray Hill and Blue Hill",
        ),
        ("largest island", "largest island", "second largest island, near the largest island"),
    ],
)
def test_roles(query, good, bad):
    assert related(query, good)
    assert not related(query, bad)


def test_direction_survives_bag_of_words():
    q = "I recall a freshwater lake north of Alpha and south of Delta. Give its area."
    assert consistent(q, "A freshwater lake north of Alpha and south of Delta.", STOP)
    assert not consistent(q, "A freshwater lake north of Delta and south of Alpha.", STOP)


def test_unrelated_superlatives():
    assert related("deepest lake", "The deepest lake on the second largest island.")
