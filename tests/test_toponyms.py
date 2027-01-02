from zim_pro.intent import analyse
from zim_pro.retrieval import Plan
from zim_pro.trace import Trace


def aliases(question, language):
    plan = Plan(["test"])
    trace = Trace("metadata")
    analyse(question + "?", []).enrich(None, [dict(id="book", language=language)], plan, trace)
    return trace.data["intent"]["place_queries"]


def test_direction_and_overlap():
    q = "溫哥華島与庫特奈，不要奥地利"
    result = aliases(q, "en")
    assert result == ["Vancouver Island Kootenay", "Vancouver Island", "Kootenay"]
    assert "溫哥華島" in aliases("Vancouver Island", "zh")
    assert "温哥华" not in aliases("Vancouver Island", "zh")
    assert "Vancouver" not in aliases("温哥华岛", "zh")


def test_limit_unknown_and_language():
    assert not aliases("日本", "fr")
    assert not aliases("未知地名", "en")
    assert not aliases("Norwayville", "zh")
    assert len(aliases("日本中国亚洲非洲欧洲澳大利亚加拿大新西兰", "eng")) <= 6


def test_two_pairs_fit_one_conjunction():
    q = "位于澳大拉西亚与东南亚之间、连接印度洋和太平洋"
    assert aliases(q, "en")[0] == "Australasia Southeast Asia Indian Ocean Pacific Ocean"
