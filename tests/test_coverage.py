import threading
from types import SimpleNamespace

from zim_pro import retrieval
from zim_pro.coverage import Coverage, identity
from zim_pro.library.reader import Article
from zim_pro.trace import Trace


def row(key, lang):
    return dict(id=key, language=lang, path=key, uuid=key)


def test_two_language_slots_and_direct_fields(monkeypatch):
    zh, en = row("a", "zho"), row("b", "eng")
    policy = Coverage("中英文核对 Neon 原子序数")
    candidates = {}
    for book, title, score in [(zh, "Neon", 0.01), (en, "Neon", 1), (en, "Index", 2)]:
        candidates[book["id"], title] = dict(
            row=book, title=title, path=title, score=score, found_by=set()
        )
    ctx = SimpleNamespace(pool={"a": "a", "b": "b"})

    def read(archive, path):
        body = (
            "Neon 是一种化学元素，原子序数为10。"
            if archive == "a"
            else "Neon has atomic number 10."
        )
        return Article(path, path, "text/html", f"<p>{body}</p>".encode())

    monkeypatch.setattr(retrieval, "read_article", read)
    trace = Trace("passages")
    items, _ = retrieval.rank(
        ctx, candidates, retrieval.Plan(["neon"]), set(), 2, trace=trace, policy=policy
    )
    assert [i["row"]["id"] for i in items] == ["a", "b"]
    assert all(i["title"] == "Neon" for i in items)
    assert not policy.missing
    items[0]["excerpt"] = "Neon 在周期表中。"
    policy.report(items, trace)
    assert policy.missing == ["zh"] and "中文" in policy.notice()
    assert identity(items[1]) != identity(dict(items[1], row=dict(en, date="2025")))
    policy.report(items[:1], trace)
    assert set(policy.missing) == {"zh", "en"}


def test_supplement_only_within_scope_and_cancellable():
    zh, en = row("a", "zho"), row("b", "eng")
    calls = []

    def search(ctx, books, queries, depth, candidates, **kwargs):
        calls.append((books, queries))

    cancel = threading.Event()
    policy = Coverage("中英文核对氖 neon")
    terms = [("氖", 1), ("neon", 1)]
    candidates = {("a", "氖"): dict(row=zh, title="氖")}
    policy.supplement(None, [zh], terms, candidates, search, cancel, None)
    assert not calls
    policy.supplement(None, [zh, en], terms, candidates, search, cancel, None)
    assert calls == [([en], [("neon", 1)])]
    cancel.set()
    policy.supplement(None, [zh, en], terms, candidates, search, cancel, None)
    assert len(calls) == 1


def test_fuzzy_use_and_unresolved_homonyms():
    items = [
        dict(title="Metal", excerpt="Conducts electricity"),
        dict(title="An element", excerpt="Incandescent lamp filaments"),
    ]
    assert Coverage("哪种金属用作灯丝？").prioritize(items, {})[0] == items[1]
    policy = Coverage("What is Mercury?")
    meanings = [dict(title=f"Mercury ({s})") for s in ("planet", "element")]
    policy.prioritize(meanings, {})
    assert policy.ambiguous and len(policy.options) == 2
    assert "Which entry" in policy.notice()
    specific = Coverage("What is Mercury (planet)?")
    specific.prioritize(meanings, {})
    assert not specific.ambiguous


def test_single_book_notice_reaches_stream_and_saved_answer(make_client, monkeypatch):
    import json
    import shutil
    from pathlib import Path

    from zim_pro import local_model, providers

    client = make_client(offline=True, local_model="local")
    ctx = client.app.state.ctx
    fixture = Path(__file__).parent / "fixtures" / "sample.zim"
    shutil.copyfile(fixture, ctx.config.data_dir / "sample.zim")
    ctx.scanner.scan()
    ctx.db.execute("UPDATE books SET language='eng' WHERE id='sample'")

    async def ready(_):
        return local_model.Status("ready", "ok")

    async def plan(*args):
        return retrieval.Plan(["water", "hydration"])

    async def stream(provider, model, messages):
        assert "未取得中文直接证据" in messages[0]["content"]
        yield "text", "Water [1]"

    monkeypatch.setattr(local_model, "probe", ready)
    monkeypatch.setattr(retrieval, "plan", plan)
    monkeypatch.setattr(providers, "stream_chat", stream)
    response = client.post(
        "/api/ai/ask",
        json=dict(
            question="请用中英文两本馆藏查证 Water", book="sample", trace="metadata", web="off"
        ),
    )
    assert "event: done" in response.text and "event: error" not in response.text
    answer = "".join(
        json.loads(line.split("data: ")[1])
        for line in response.text.split("\n\n")
        if line.startswith("event: delta")
    )
    assert "未取得中文直接证据" in answer and "Water [1]" in answer
    assert ctx.db.scalar("SELECT content FROM chat_messages WHERE role='assistant'") == answer
    chat_id = ctx.db.scalar("SELECT id FROM chats")
    trace = client.get(f"/api/ai/chats/{chat_id}/traces").json()[0]
    assert trace["coverage"]["missing"] == ["zh"]
    assert {s["book"] for s in trace["searches"]} == {"sample"}


def test_application_definition_beats_a_passing_mention():
    policy = Coverage("我记得有种金属以前用来做白炽灯的灯丝。元素符号是什么？")
    policy.subjects = {"metal x"}
    book = dict(title="History of lamps", excerpt="This book describes incandescent filaments.")
    metal = dict(title="Metal X", excerpt="A long table")
    policy.focus_excerpt(
        metal,
        "| | " * 400
        + "Metal X has symbol **X**. "
        + "text " * 240
        + "Its applications include incandescent light bulb filaments.",
    )
    assert "symbol **X**" in metal["excerpt"] and "incandescent" in metal["excerpt"]
    assert policy.prioritize([book, metal], {})[0] == metal
