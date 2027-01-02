from types import SimpleNamespace

from zim_pro import retrieval
from zim_pro.coverage import Coverage
from zim_pro.library.reader import Article
from zim_pro.trace import Trace

Q = "I recall a small glacial lake in Kent. Identify its English name and elevation."


def rank(monkeypatch, question, targets):
    pages = {}
    candidates = {}
    for i, name in enumerate(["One", "Two", "Three", *targets]):
        lead = "a small glacial lake in Kent" if name in targets else "a dry desert in Utah"
        rows = "<tr><th>Area</th><td>30 km²</td></tr>" * 9
        body = (
            f"<p>{name} is {lead} near the coast.</p><p>{'sand ' * 900}</p>"
            f'<table class="infobox">{rows}<tr><th>Elevation</th><td>120 m</td></tr></table>'
        )
        pages[name] = Article(name, name, "text/html", body.encode())
        candidates["book", name] = dict(
            title=name, path=name, row=dict(id="book", path="x"), score=1 / (i + 1), found_by=[]
        )
    trace = Trace("metadata")
    reads = []

    def read(_, key):
        reads.append(key)
        return pages[key]

    monkeypatch.setattr(retrieval, "read_article", read)
    chosen, n = retrieval.rank(
        SimpleNamespace(pool={}),
        candidates,
        retrieval.Plan(queries=["sand"]),
        set(),
        2,
        True,
        trace,
        Coverage(question),
    )
    assert len(reads) == n == len(pages)
    assert len(chosen) <= 2
    return chosen, trace.data["candidates"]


def test_rescue_and_keep_competing_evidence(monkeypatch):
    chosen, entries = rank(monkeypatch, Q, ["Alpha", "Beta"])
    assert {r["title"] for r in chosen} == {"Alpha", "Beta"}
    for r in chosen:
        assert "Elevation | 120 m" in r["excerpt"][:100]
        assert len(r["excerpt"]) <= 2400
    assert sum(e["reread"] == "identity_and_fields" for e in entries) == 2


def test_no_evidence_or_direct(monkeypatch):
    chosen, entries = rank(monkeypatch, Q, [])
    assert all(e["reread"] == "unmatched" for e in entries)
    assert chosen[0]["title"] == "One"
    _, entries = rank(monkeypatch, "What is the elevation of Alpha?", ["Alpha"])
    assert all("reread" not in e for e in entries)


def test_preserve_location_sentence():
    from zim_pro.reread import inspect_page

    intro = "Oak is a small glacial lake in Kent. It lies near Garden Village."
    article = Article("Oak", "Oak", "text/html", f"<p>{intro}</p>".encode())
    item = dict(article=article, title="Oak", excerpt="other")
    assert inspect_page(item, Q, {"elevation"}, 2400) == 1
    assert item["excerpt"].startswith(intro)
    item["excerpt"] = "other"
    assert inspect_page(item, Q, {"elevation"}, 42) == 1
    assert "Garden" not in item["excerpt"]


def test_casefold_question_and_title_before_checking_coverage():
    policy = Coverage("请核对中英文条目 山峰 和 Großer Berg 中的海拔。")
    item = dict(row=dict(language="en"), title="Großer Berg", excerpt="Elevation | 40 m")
    assert policy.direct(item)
    policy.report([item], None)
    assert policy.missing == ["zh"]
    assert not policy.relevant(dict(item, title="Großer Ber"))
