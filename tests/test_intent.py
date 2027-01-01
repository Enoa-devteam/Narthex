from types import SimpleNamespace

import pytest

from zim_pro import retrieval
from zim_pro.intent import analyse
from zim_pro.trace import Trace


@pytest.mark.parametrize("name", ["钨", "鎢", "Tungsten", "wolfram"])
def test_original_aliases_and_fields(name):
    question = f"{name}的元素符号和原子序數是什么？请用英文回答"
    intent = analyse(question, [])
    trace = Trace("metadata")
    plan = retrieval.Plan(["chemical element"])
    intent.enrich(None, [], plan, trace)
    assert trace.data["intent"]["original"] == question
    assert intent.fields == ["symbol", "atomic_number"]
    assert (intent.question_language, intent.answer_language) == ("zh", "en")
    assert intent.search_languages == []
    assert {"钨", "鎢", "Tungsten", "Wolfram"} <= set(plan.aliases)
    assert ("chemical element", 1.0) in retrieval.search_list(plan)


async def test_timeout_and_redirect_stay_in_scope(monkeypatch):
    rows = [{"id": k, "path": k, "language": k} for k in ("eng", "zho", "deu")]
    question = "请从英文资料查证《Quicksilver》的原子序数，用中文回答。"
    intent = analyse(question, rows)
    assert intent.restrict(rows[1:]) == []
    assert intent.restrict(rows) == rows[:1]

    async def timeout(*args):
        raise TimeoutError

    monkeypatch.setattr(retrieval, "complete", timeout)
    plan = await retrieval.plan(None, "mock", question, [], intent.restrict(rows))
    assert plan and "timed out" in plan.note
    target = SimpleNamespace(title="Mercury", is_redirect=False)
    entry = SimpleNamespace(is_redirect=True, get_redirect_entry=lambda: target)
    archive = SimpleNamespace(has_entry_by_title=lambda s: True, get_entry_by_title=lambda s: entry)
    trace = Trace("metadata")
    intent.enrich(SimpleNamespace(pool={"eng": archive}), intent.restrict(rows), plan, trace)
    assert plan.aliases[:2] == ["Mercury", "Quicksilver"]
    assert trace.data["intent"]["effective_languages"] == ["en"]


def test_model_suggestion_is_not_a_user_entity():
    plan = retrieval.Plan(["tungsten wire"])
    trace = Trace("metadata")
    analyse("灯丝材料是什么？", []).enrich(None, [], plan, trace)
    assert trace.data["intent"]["unverified_suggestions"] == ["Tungsten"]
    assert not trace.data["intent"]["entities"]
    assert "钨" in plan.aliases
    assert analyse("请核对中英文两本馆藏", []).search_languages == ["zh", "en"]
