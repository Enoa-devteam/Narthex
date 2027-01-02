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
