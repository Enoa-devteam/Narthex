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


async def test_fenced_payload_must_still_be_one_object(monkeypatch):
    t = SimpleNamespace(data={}, by_key={})
    rows = [item("Beta", quote)]
    payload = "```json\n" + semantic.json.dumps({"id": 1, "quote": quote}) + "\n```"
    for raw, expected in (
        (payload, "verified"),
        (payload + " Extra", "malformed"),
        (payload * 2, "malformed"),
        (payload + " " * 2100, "malformed"),
    ):

        async def reply(*args, text=raw):
            return text

        monkeypatch.setattr(semantic, "complete", reply)
        await semantic.reorder(SimpleNamespace(local={}), "x", q, rows, t)
        assert t.data["rerank"]["result"] == expected


def test_geographic_constraints():
    from zim_pro.clues import consistent

    assert consistent("记得是北部的寒冷沙漠和草原", "Northern cold desert and grassland", set())
    assert not consistent("记得是北部的寒冷沙漠和草原", "Northern cold desert", set())
    assert not consistent("最南端的高原和草原", "northernmost plateau and grassland", set())


def test_rank_and_named_subject():
    from zim_pro.clues import consistent
    from zim_pro.entities import STOP, identity_evidence

    q = "I recall the largest freshwater lake in the region. Give its area."
    assert not consistent(q, "The second-largest freshwater lake in the region.", STOP)
    assert not consistent(q, "A large freshwater lake in the region.", STOP)
    assert consistent(q, "The largest freshwater lake in the region.", STOP)
    q = "What is the formula of Alpha Blue? Include both units."
    assert not identity_evidence(
        q, dict(qualifier="lead", subject="Other", quote="Other and Alpha Blue both have units.")
    )


def test_place_mentioned_in_definition_is_not_the_subject():
    from zim_pro.clues import consistent

    q = "记得是岛屿和半岛之间的海湾。"
    assert not consistent(q, "Example is a peninsula between an island and a bay.", set())
    assert not consistent(q, "The peninsula extends between an island and a bay.", set())
    assert consistent(q, "Example is a bay between an island and a peninsula.", set())


def test_between_needs_both_anchors():
    from zim_pro.clues import between_matches

    q = "记得有座山位于Alpha和Delta之间。"
    assert between_matches(q, "A mountain between Delta and Alpha.")
    assert not between_matches(q, "A mountain between Alpha and Gamma.")
    assert not between_matches(
        "记得是位于东半岛和西半岛之间的海湾。", "A gulf between some peninsula and a port."
    )
