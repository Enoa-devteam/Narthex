import json
from pathlib import Path
from types import SimpleNamespace

from libzim.reader import Archive

from zim_pro import retrieval, titles
from zim_pro.trace import Trace

FIXTURES = Path(__file__).parent / "fixtures"


def test_b02_frozen_votes_change_read_seat_not_rrf_or_budget(monkeypatch):
    baseline = json.loads((FIXTURES / "b02.json").read_text(encoding="utf8"))
    row = {"id": baseline["book"], "path": "unused"}
    plan = retrieval.Plan(**{k: baseline["plan"][k] for k in ("queries", "keywords")})
    candidates = {
        (row["id"], t): dict(title=t, path=t, row=row, score=score, found_by=set())
        for t, score in baseline["candidates"]
    }
    probes = titles.probes(
        "钨的元素符号和原子序数是什么？请用中文简短回答并引用资料。", retrieval.search_list(plan)
    )
    target = SimpleNamespace(is_redirect=False, path="钨", title="钨")
    archive = SimpleNamespace(
        has_entry_by_title=lambda t: t == "钨", get_entry_by_title=lambda t: target
    )
    trace = Trace("metadata")
    titles.add_titles(archive, row, probes, candidates, trace)
    reads = []
    monkeypatch.setattr(retrieval, "read_article", lambda a, p: reads.append(p))
    retrieval.rank(
        SimpleNamespace(pool={"unused": None}), candidates, plan, {row["id"]}, 6, True, trace
    )
    item = trace.data["candidates"][24]
    assert item["weighted_rank"] == 26 and item["shortlist"] == 1
    assert len(reads) == 24 and reads[0] == "钨"
    assert sum(c["reserved"] for c in trace.data["candidates"]) == 1


def test_title_without_fulltext_and_redirect_collapse():
    archive = Archive(str(FIXTURES / "sample.zim"))
    row = {"id": "b"}
    candidates = {}
    assert titles.add_titles(archive, row, ["water"], candidates) == 1
    assert ("b", "A/water") in candidates
    target = SimpleNamespace(title="Water", path="A/water", is_redirect=False)
    alias = SimpleNamespace(path="A/h2o", is_redirect=True, get_redirect_entry=lambda: target)
    candidates["b", "A/h2o"] = dict(found_by={"liquid"}, score=0.2)
    redirect = SimpleNamespace(
        has_entry_by_title=lambda t: True, get_entry_by_title=lambda t: alias
    )
    titles.add_titles(redirect, row, ["H2O"], candidates)
    assert len(candidates) == 1 and candidates["b", "A/water"]["score"] == 0.2
    assert titles.disambiguation("Mercury", "Mercury may refer to:")
    assert not titles.disambiguation("Mercury", "Mercury is an element.")


def test_exact_budget_preserves_ordinary_hits():
    ordinary = dict(row={"id": "b"}, score=100)
    assert titles.reading_order([ordinary], None) == [ordinary]
    hits = [dict(row={"id": "b"}, score=i, exact=["x"], title_priority=i) for i in range(10)]
    result = titles.reading_order([ordinary, *hits], None)
    assert result[:3] == [hits[0], hits[1], ordinary]
