import json
from types import SimpleNamespace

import pytest

from zim_pro import semantic, spatial

lead = "Cove is a lake in Kent north of Dale between Hill and Bank."
link = dict(
    subject="Cove", relation="between", objects=["Hill", "Bank"], direction="", qualifiers=["Kent"]
)
north = dict(subject="Cove", relation="of", objects=["Dale"], direction="north", qualifiers=[])


def test_two_links_bound_to_original():
    result = spatial.verify([north, link], "Cove", lead, lead)
    assert [lead[slice(*x["relation"])] for x in result["links"]] == ["of", "between"]
    assert lead[slice(*result["links"][0]["direction"])] == "north"
    assert lead[slice(*result["links"][1]["qualifiers"][0])] == "Kent"


@pytest.mark.parametrize(
    "bad",
    [
        dict(link, objects=["Bank", "Hill"]),
        dict(north, direction="south"),
        dict(link, subject="Dale"),
        dict(link, qualifiers=["Spain"]),
        dict(link, objects=[{}]),
        {},
        None,
    ],
)
def test_reject_bad_frame(bad):
    assert not spatial.verify([link, bad], "Cove", lead, lead)


def test_no_cross_subject():
    text = "Cove is a lake. Its neighbour lies between Hill and Bank."
    assert not spatial.verify([dict(link, qualifiers=[])], "Cove", text, text)


async def test_local_rerank(monkeypatch):
    q = "I recall a lake in Kent north of Dale between Hill and Bank. Identify this lake."

    async def reply(*args):
        assert "links array" in args[-1][0]["content"]
        return json.dumps(dict(id=1, quote=lead, links=[north, link]))

    monkeypatch.setattr(semantic, "complete", reply)
    trace = SimpleNamespace(data={}, by_key={})
    row = dict(
        title="Cove",
        path="Cove",
        row=dict(id="book"),
        excerpt="...",
        records=[
            dict(
                subject="Cove",
                property="name",
                quote=lead,
                qualifier="lead",
                locator=dict(kind="paragraph"),
            )
        ],
    )
    await semantic.reorder(SimpleNamespace(local={}), "local", q, [row], trace)
    assert trace.data["rerank"]["result"] == "verified"
    assert len(trace.data["rerank"]["spatial"]["links"]) == 2
    assert row["excerpt"].startswith(lead)


def test_a_single_correct_clause_cannot_replace_two():
    from zim_pro.clues import consistent
    from zim_pro.entities import STOP

    q = "记得是位于日本和中国之间、连接黑海和地中海的海峡。"
    body = (
        "Example is a strait between Japan and China. "
        "It connects the Black Sea and the Mediterranean Sea."
    )
    a = dict(link, subject="Example", objects=["Japan", "China"], qualifiers=[])
    b = dict(a, relation="connects", objects=["Black Sea", "Mediterranean Sea"])
    assert consistent(q, body, STOP)
    assert spatial.verify([a, b], "Example", body, body, q)
    assert not spatial.verify([a], "Example", body, body, q)
    for bad in [
        body.replace("It", "Another channel"),
        body.replace("Japan", "Turkey"),
        body.replace("Black Sea", "Atlantic Ocean"),
    ]:
        assert not consistent(q, bad, STOP)
        assert not spatial.verify([a, b], "Example", bad, bad, q)
    assert not consistent(q.replace("和中国", "和未知岛"), body, STOP)


def test_region_direction_binding():
    from zim_pro.clues import consistent
    from zim_pro.entities import STOP

    q = "记得是中国西北部分隔Alpha和Beta的半岛。"
    body = "Example is a peninsula in northwestern China. It separates Alpha from Beta."
    assert consistent(q, body, STOP)
    assert not consistent(q, body.replace("northwestern", "northeastern"), STOP)
