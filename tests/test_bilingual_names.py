from zim_pro.intent import analyse, matches
from zim_pro.verification import subjects


def test_bilingual_names_are_lookup_seeds_only():
    assert analyse("Gold 的原子序数是什么？", []).answer_language == "zh"
    assert subjects("", "Gold")[0] == "金"
    assert subjects("", "金")[2] == "Gold"
    assert [g[2] for _, g in matches("水银的元素符号？")] == ["Mercury"]
    assert not list(matches("哪种金属用于灯丝？"))
    assert not list(matches("golden age"))
    assert not list(matches("Au"))
    assert subjects("", "Unknown") == ("Unknown",)
