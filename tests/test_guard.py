import json
import shutil
from pathlib import Path

import pytest

from zim_pro import local_model, providers, retrieval
from zim_pro.api.ai import Question, ask
from zim_pro.guard import extract


@pytest.fixture
def guarded(make_client, monkeypatch):
    client = make_client(offline=True, local_model="local")
    ctx = client.app.state.ctx
    shutil.copy(
        Path(__file__).parent / "fixtures" / "sample.zim", ctx.config.data_dir / "sample.zim"
    )
    ctx.scanner.scan()

    async def ready(_):
        return local_model.Status("ready", "ok")

    async def plan(*args):
        return retrieval.Plan(["hydration"])

    monkeypatch.setattr(local_model, "probe", ready)
    monkeypatch.setattr(retrieval, "plan", plan)
    return client


def events(response):
    return [
        (x.splitlines()[0][7:], json.loads(x.splitlines()[1][6:]))
        for x in response.text.split("\n\n")
        if x.startswith("event: ")
    ]


def test_no_draft_or_fake_citation_and_separate_opt_in(guarded, monkeypatch):
    calls = []

    async def reply(provider, model, messages):
        calls.append(True)
        yield "reasoning", "PRIVATE"
        yield "text", "Unsupported operation [99] [1]"

    monkeypatch.setattr(providers, "stream_chat", reply)
    question = "冷战海底窃听行动叫什么？馆藏有依据吗？"
    result = guarded.post("/api/ai/ask", json=dict(question=question))
    stream = events(result)
    names = [k for k, _ in stream]
    assert (
        names.index("sources")
        < names.index("verification")
        < names.index("delta")
        < names.index("done")
    )
    assert len(calls) == 1 and "PRIVATE" not in result.text and "Unsupported" not in result.text
    assert "thinking" not in names
    assert "不足" in dict(stream)["delta"]
    extra = guarded.post("/api/ai/ask", json=dict(question=question, allow_supplement=True))
    assert len(calls) == 3
    answer = dict(events(extra))["delta"]
    assert "未经馆藏核实" in answer and "Unsupported" in answer
    assert "[99]" not in answer and "[1]" not in answer
    assert "PRIVATE" not in extra.text


def test_error_cannot_publish_or_persist_partial_draft(guarded, monkeypatch):
    async def fail(*args):
        yield "text", "UNVERIFIED"
        raise providers.AIError("aborted")

    monkeypatch.setattr(providers, "stream_chat", fail)
    reply = guarded.post("/api/ai/ask", json={"question": "What is hydration?"})
    assert "UNVERIFIED" not in reply.text and "event: error" in reply.text
    row = guarded.app.state.ctx.db.one(
        "SELECT content,error FROM chat_messages WHERE role='assistant'"
    )
    assert row["error"] and not row["content"]


async def test_stop_after_validation_never_stores_a_success(guarded, monkeypatch):
    async def stream(*args):
        yield "text", "Water [1]"

    monkeypatch.setattr(providers, "stream_chat", stream)
    ctx = guarded.app.state.ctx
    response = await ask(Question(question="What is hydration?"), ctx)
    async for block in response.body_iterator:
        if block.startswith("event: verification"):
            break
    await response.body_iterator.aclose()
    row = ctx.db.one("SELECT content,error FROM chat_messages WHERE role='assistant'")
    assert not row["content"] and "Cancelled" in row["error"]


def test_exact_extract_renumbers_from_server_and_rejects_fragments():
    page = dict(n=3, title="Water", body="Water helps hydration. Do not omit qualifiers.")
    ok = extract("What helps hydration?", "Water helps hydration. [120]", [page], "searched")
    assert ok["lines"] == ["“Water helps hydration.” [3]"]
    for draft in ("helps hydration.", "Wrong [1]", "Water helps hydration. [1] made up"):
        assert not extract("What helps hydration?", draft, [page], "searched")["lines"]
