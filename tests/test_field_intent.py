import pytest

from zim_pro.intent import analyse
from zim_pro.verification import adjudicate


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("请问测试元素在周期表里的周期和族号？", {"period", "group"}),
        ("某元素在周期表中的序号是多少？", {"atomic_number"}),
        ("週期表上的序號和化學符號", {"atomic_number", "symbol"}),
        ("化学式、密度和沸点，不要混入相对原子质量", {"formula", "density", "boiling_point"}),
        ("The atomic number and symbol, not atomic mass or group", {"atomic_number", "symbol"}),
        ("Which period of the periodic table?", {"period"}),
        ("不要写族号，只要原子序数", {"atomic_number"}),
        ("Give the molecular formula without the density", {"formula"}),
        ("家族的历史", set()),
    ],
)
def test_requested_fields(prompt, expected):
    assert set(analyse(prompt, []).fields) == expected


def test_verifier_does_not_add_rejected_or_neighboring_fields():
    result = adjudicate("元素在周期表中的序号，不要给出族号。", [], "searched")
    assert result["missing"] == ["atomic_number"]
