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


def test_character_inside_noun_is_not_a_subject():
    for word in ("铁轨", "银幕", "奖金", "铅笔", "黄金周", "金属", "碳酸"):
        assert not list(matches(f"{word}的英文名是什么？"))
    assert [g[2] for _, g in matches("金元素的化学符号是什么？")] == ["Gold"]
    assert [g[2] for _, g in matches("比较元素铜和银的性质")] == ["Silver", "Copper"]
    assert [g[2] for _, g in matches("水银和银的区别")] == ["Silver", "Mercury"]
