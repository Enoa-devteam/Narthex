from threading import Event

import pytest

from zim_pro import vectors
from zim_pro.trace import Trace


async def test_merge(monkeypatch, tmp_path):
    row = dict(id="local")

    def nearby(folder, rows, q, cancel):
        assert rows == [row]
        return [(row, "ok", [("a", "A", 0.91), ("b", "B", 0.85)])]

    monkeypatch.setattr(vectors, "nearest", nearby)
    t = Trace("metadata")
    c = {("local", "a"): dict(found_by={"alias"}, score=1.0, exact=["A"])}
    await vectors.supplement(tmp_path, [row], "clue", c, t, None)
    assert len(c) == 2 and c["local", "a"]["score"] > 1
    assert c["local", "a"]["exact"] == ["A"] and "alias" in c["local", "a"]["found_by"]
    assert t.data["vectors"]["books"][0]["hits"][0]["path"] == "a"
    assert t.data["searches"][-1]["mode"] == "semantic"


@pytest.mark.parametrize("fail", [TimeoutError, ImportError])
async def test_fallback(fail, tmp_path, monkeypatch):
    def error(*args):
        raise fail()

    monkeypatch.setattr(vectors, "nearest", error)
    t = Trace("metadata")
    candidates = {}
    await vectors.supplement(tmp_path, [], "q", candidates, t, None)
    assert t.data["vectors"]["fallback"] and not candidates and not t.data["searches"]


async def test_cancellation(monkeypatch, tmp_path):
    event = Event()

    def cancel(*args):
        event.set()
        return [(dict(id="local"), "ok", [("a", "A", 0.9)])]

    monkeypatch.setattr(vectors, "nearest", cancel)
    c = {}
    await vectors.supplement(tmp_path, [], "q", c, None, event)
    assert not c
    await vectors.supplement(None, [], "q", c, None, None)
    assert not c


def test_vector_entries_exclude_navigation():
    from types import SimpleNamespace

    def article(title, html):
        item = SimpleNamespace(mimetype="text/html", content=html.encode())
        return SimpleNamespace(path=title, title=title, is_redirect=False, get_item=lambda: item)

    paragraph = "<p>This is a long enough paragraph to be indexed.</p>"
    pages = [
        SimpleNamespace(is_redirect=True),
        article("Alias", '<meta http-equiv=" REFRESH " content="0;url=/target">' + paragraph),
        article("Category:Region", paragraph),
        article("分類:地區", paragraph),
        article("Short", "<p>see also</p>"),
        article("Target", '<meta http-equiv="content-type"><p>stub</p>' + paragraph),
    ]
    archive = SimpleNamespace(all_entry_count=len(pages), _get_entry_by_id=pages.__getitem__)
    assert list(vectors.entries(archive)) == [
        ("Target", "Target", "passage: Target This is a long enough paragraph to be indexed.")
    ]


def test_reject_stale_index(tmp_path):
    import json

    np = pytest.importorskip("numpy")
    path = tmp_path / "old.npz"
    meta = dict(
        uuid="abc", encoder=vectors.WEIGHTS, version="e5-small-v1-48", pages=[["page", "title"]]
    )
    np.savez(
        path,
        meta=np.frombuffer(json.dumps(meta).encode(), dtype=np.uint8),
        matrix=np.ones((1, vectors.DIM), dtype=np.float32),
    )
    with pytest.raises(ValueError, match="Incompatible"):
        vectors.load_index(path, 0, "abc")
