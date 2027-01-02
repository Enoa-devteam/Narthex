from zim_pro.retrieval import parse_plan, search_list
from zim_pro.trace import Trace


def test_spans_and_scope():
    q = "查 Blue River 的长度，不要面积"
    p = parse_plan(
        'QUERIES: river\nBOOKS: bad, abc\nINTENT: {"subject":"Blue River",'
        '"field":"面积","conditions":["不要面积"]}',
        {"abc"},
        q,
    )
    assert p.structure == {"subject": "Blue River", "conditions": ["不要面积"]}
    assert p.books == ["abc"] and p.queries == ["river"]
    assert search_list(p)[0] == ("Blue River", 1.0)
    t = Trace("strict")
    t.plan([], [], p)
    assert t.data["plan"]["spans"] == p.structure


def test_fail_closed():
    for s in (
        "{",
        '{"clues":"sea"}',
        '{"field":2}',
        '{"subject":"Venus"}',
        '{"value":"1"}',
        '{"clues":["sea"]}\nINTENT: {}',
        '{"subject":{"name":1}}',
    ):
        p = parse_plan("QUERIES: lake\nINTENT: " + s, set(), "sea")
        assert not p.structure and search_list(p) == [("lake", 1.0)]
    assert not parse_plan('QUERIES: sea\nINTENT: {"subject":"sea"}', set()).structure


async def test_local_contract(monkeypatch):
    from types import SimpleNamespace

    from zim_pro import retrieval

    async def complete(provider, model, messages):
        prompt = messages[0]["content"]
        if provider.local is not None:
            assert prompt.index("INTENT:") < prompt.index("QUERIES:")
        else:
            assert "INTENT:" not in prompt
        return 'INTENT：{"subject":"汞","relation":"not copied","field":"熔点"}\nQUERIES: mercury'

    monkeypatch.setattr(retrieval, "complete", complete)
    for local in (None, {}):
        p = await retrieval.plan(SimpleNamespace(local=local), "model", "汞的熔点是多少？", [], [])
        assert p.structure == ({} if local is None else {"subject": "汞", "field": "熔点"})
        assert p.queries == ["mercury"]
