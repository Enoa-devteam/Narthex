import asyncio
from types import SimpleNamespace

import pytest

from zim_pro import semantic

q = "I recall a white crystalline powder. Identify this substance."
quote = "Beta is a white crystalline powder used in lamps."


def item(name, text):
    return dict(
        title=name,
        path=name,
        row=dict(id="book"),
        excerpt="other",
        records=[dict(subject=name, qualifier="lead", property="name", locator={}, quote=text)],
    )


@pytest.mark.parametrize(
    "answer,expected",
    [
        ({"id": 2, "quote": quote}, "verified"),
        ({"id": True, "quote": quote}, "unverified"),
        ({"id": 8, "quote": quote}, "unverified"),
        ({"id": 2, "quote": quote + "!"}, "unverified"),
        ({"id": 2, "quote": "used in lamps."}, "unverified"),
        ({}, "unverified"),
        (TimeoutError(), "unavailable"),
    ],
)
async def test_rank(monkeypatch, answer, expected):
    async def reply(*args):
        if isinstance(answer, Exception):
            raise answer
        return semantic.json.dumps(answer)

    monkeypatch.setattr(semantic, "complete", reply)
    t = SimpleNamespace(data={}, by_key={})
    rows = [item("Red", "Red is a beautiful red mineral."), item("Beta", quote)]
    await semantic.reorder(SimpleNamespace(local={}), "x", q, rows, t)
    assert t.data["rerank"]["result"] == expected
    assert (rows[0]["title"] == "Beta") == (expected == "verified")
    if expected == "verified":
        assert quote in rows[0]["excerpt"]


async def test_ambiguous_cloud_and_cancellation(monkeypatch):
    async def reply(*args):
        raise asyncio.CancelledError()

    monkeypatch.setattr(semantic, "complete", reply)
    t = SimpleNamespace(data={}, by_key={})
    rows = [item("Beta", quote), item("Gamma", quote.replace("Beta", "Gamma"))]
    await semantic.reorder(None, "x", q, rows, t)
    assert not t.data
    await semantic.reorder(SimpleNamespace(local={}), "x", q, rows, t)
    assert t.data["rerank"]["result"] == "ambiguous"
    with pytest.raises(asyncio.CancelledError):
        await semantic.reorder(SimpleNamespace(local={}), "x", q, rows[:1], t)
