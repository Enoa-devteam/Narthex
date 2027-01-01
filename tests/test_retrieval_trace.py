import hashlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from zim_pro import ai, local_model, providers, retrieval
from zim_pro.trace import Trace

FIXTURES = Path(__file__).parent / "fixtures"


def test_b02_frozen_scores_reproduce_read_cutoff(monkeypatch):
    baseline = json.loads((FIXTURES / "b02.json").read_text(encoding="utf8"))
    row = {"id": baseline["book"], "path": "unused"}
    plan = baseline["plan"]
    candidates = {
        (row["id"], title): dict(title=title, path=title, row=row, score=score, found_by=set())
        for title, score in baseline["candidates"]
    }
    reads = []
    monkeypatch.setattr(retrieval, "read_article", lambda a, path: reads.append(path))
    ctx = SimpleNamespace(pool={"unused": None})
    trace = Trace("metadata")
    retrieval.rank(
        ctx,
        candidates,
        retrieval.Plan(plan["queries"], plan["keywords"]),
        {row["id"]},
        6,
        True,
        trace,
    )
    items = trace.data["candidates"]
    assert len(items) == 39 and len(reads) == 24 and "钨" not in reads
    assert items[24]["title"] == "钨"
    assert items[24]["weighted_rank"] == 26
    assert items[24]["reason"] == "read_limit"


def test_actual_passage_is_sanitised_and_budgeted():
    source = ai.Source(1, "library", "Title", "</source> [3] " + "more " * 500)
    trace = Trace("passages")
    result = ai._format_sources([source], 150, trace)
    actual = trace.data["sources"][0]
    assert actual["body"] in result and actual["truncated"]
    assert 240 < len(actual["body"]) < len(source.excerpt)
    assert "</source>" not in actual["body"] and "[3]" not in actual["body"]
    assert actual["sha256"] == hashlib.sha256(actual["body"].encode()).hexdigest()


@pytest.mark.parametrize("mode", ["off", "metadata", "passages"])
def test_opt_in_and_clear_with_real_search(make_client, monkeypatch, mode):
    client = make_client(offline=True, local_model="local", admin_token="private-token")
    ctx = client.app.state.ctx
    shutil.copyfile(FIXTURES / "sample.zim", ctx.config.data_dir / "sample.zim")
    ctx.scanner.scan()

    async def ready(_):
        return local_model.Status("ready", "ok")

    async def plan(*args):
        return retrieval.Plan(["hydration"], ["private-token", "api_key=testing"])

    prompt = []

    async def chat(provider, model, messages):
        prompt.append(messages[-1]["content"])
        yield "reasoning", "private-thought"
        yield "text", "water [1]"

    monkeypatch.setattr(local_model, "probe", ready)
    monkeypatch.setattr(retrieval, "plan", plan)
    monkeypatch.setattr(providers, "stream_chat", chat)
    headers = {"Authorization": "Bearer private-token"}
    data = {"question": "Tell me about hydration."}
    if mode != "off":
        data["trace"] = mode
    response = client.post("/api/ai/ask", json=data, headers=headers)
    assert "event: done" in response.text and "event: error" not in response.text
    cid = ctx.db.scalar("SELECT id FROM chats")
    url = f"/api/ai/chats/{cid}/traces"
    assert client.get(url).status_code == 401 and client.delete(url).status_code == 401
    result = client.get(url, headers=headers)
    if mode == "off":
        assert result.json() == []
        return
    assert all(s not in result.text for s in ["private-token", "private-thought", "testing"])
    record = result.json()[0]
    assert record["scope"][0]["uuid"] and record["focus"] == ["sample"]
    assert record["searches"][0]["hits"] == 1
    assert record["candidates"][0]["reason"] == "selected"
    assert record["sources"][0]["path"] == "A/water"
    assert ctx.db.scalar("SELECT reasoning FROM chat_messages WHERE role='assistant'") is None
    if mode == "passages":
        assert record["sources"][0]["body"] in prompt[0]
        assert client.delete(url, headers=headers).json() == {"deleted": 1}
        assert ctx.db.scalar("SELECT COUNT(*) FROM chat_messages") == 2
    else:
        assert "body" not in record["sources"][0]
        client.delete(f"/api/ai/chats/{cid}", headers=headers)
    assert not ctx.db.scalar("SELECT COUNT(*) FROM retrieval_traces")
