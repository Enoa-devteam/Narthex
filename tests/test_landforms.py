import pytest

from zim_pro.clues import consistent
from zim_pro.entities import STOP


@pytest.mark.parametrize(
    "q,lead",
    [
        (
            "记得是加拿大位于Alpha和Beta之间的山脉。",
            "Example is a mountain range between Alpha and Beta in Canada.",
        ),
        (
            "记得是连接尼罗河流域和长江流域的鞍部。",
            "Example is a saddle connecting the Nile basin to the Yangtze basin.",
        ),
        (
            "记得是奥地利高陶恩山脉西端位于Alpha和Beta之间的边境山口。",
            "Example is the border pass at the western end of the Hohe Tauern "
            "in Austria, between Alpha and Beta.",
        ),
    ],
)
def test_grouped(q, lead):
    assert consistent(q, lead, STOP)
    for bad in (
        lead.replace(" is ", " is not "),
        lead.replace("between", "near a lake between").replace(
            "connecting", "with a road connecting"
        ),
        lead.replace("Beta", "Gamma").replace("Yangtze", "Some"),
    ):
        assert not consistent(q, bad, STOP)
    if "western" in lead:
        assert not consistent(q, lead.replace("western", "eastern"), STOP)


def test_no_unknown_place():
    assert not consistent(
        "记得是加拿大位于甲山和Beta之间的山口。",
        "A is a pass between Alpha and Beta in Canada.",
        STOP,
    )


def test_two_predicates_in_either_order():
    from zim_pro.landforms import grouped_predicates

    question = "On the range separating Alpha from Beta and connecting Delta with Echo."
    lead = "Summit is a mountain. "
    lead += "It lies on the range connecting Delta with Echo, separating Alpha from Beta."
    assert grouped_predicates(question, lead)
    assert not grouped_predicates(question, lead.replace("Alpha", "Echo"))
    assert not grouped_predicates(question, lead.replace("It lies", "Another peak lies"))


def test_alternate_name_and_direction():
    q = "I recall a mountain also named Red Peak between Alpha and Beta "
    q += "southeast of Dover. Give elevation."
    lead = "Example or Red Peak is a mountain "
    lead += "between the U.S. states of Alpha and Beta southeast of Dover."
    assert consistent(q, lead, STOP)
    assert not consistent(q, lead.replace("southeast", "southwest"), STOP)
    assert not consistent(q, lead.replace("or", "near"), STOP)
