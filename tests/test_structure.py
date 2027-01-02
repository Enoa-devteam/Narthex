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
