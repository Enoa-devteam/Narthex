from types import SimpleNamespace

from zim_pro import retrieval
from zim_pro.coverage import Coverage
from zim_pro.library.reader import Article
from zim_pro.relevance import Relevance
from zim_pro.trace import Trace


def test_original_phrase_before_component_or_generic_field():
    r = Relevance("What is the chemical formula of Sodium sulfate?")
    assert r.score("Sodium sulfate", "")[0] > r.score("Sodium", "")[0]
    assert r.score("Chemical formula", "")[0] == 0
    assert Relevance("核对钨的原子序数").score("Tungsten", "")[1] == "language_variant"


def test_alias_and_nearby_description():
    r = Relevance('Which compound lists "river salt" as another name?')
    assert r.score("Delta", "Other names | River salt")[1] == "alias_context"
    assert not r.score("Else", "References to river salt")[0]
    clue = Relevance("I remember a bright orange crystalline powder containing copper")
    assert clue.score("Item", "Bright crystalline orange powder")[0] > 0
    assert clue.score("Copper", "bright orange\n\ncrystalline powder")[0] == 0


def test_rank_keeps_budgets_and_traces_the_change(monkeypatch):
    row = dict(id="test", path="archive", language="eng")
    candidates = {
        (row["id"], title): dict(title=title, path=title, row=row, score=score, found_by=set())
        for title, score in [("Noise", 1.0), ("Delta", 0.1)]
    }

    def read(archive, path):
        return Article(
            path, path, "text/html", b"<p>Background notes on the properties of salts.</p>"
        )

    monkeypatch.setattr(retrieval, "read_article", read)
    trace = Trace("metadata")
    selected, n = retrieval.rank(
        SimpleNamespace(pool={"archive": None}),
        candidates,
        retrieval.Plan(["salts"]),
        {"test"},
        1,
        True,
        trace,
        Coverage("What is the formula of Delta?"),
    )
    assert n == 2 and [s["path"] for s in selected] == ["Delta"]
    target = trace.data["candidates"][1]
    assert target["question_match"] == "question_title"
    assert target["final_score"] > target["original_score"] and target["reason"] == "selected"
