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


def test_only_ambiguity_of_the_actual_requested_term_blocks():
    short = dict(title="Orange", ambiguous=True)
    full = [dict(title="Orange mineral", excerpt="A mineral")]
    for question, ambiguous in [
        ("What is Orange mineral?", False),
        ("Compare Orange mineral with Orange", True),
        ("What is Orange?", True),
    ]:
        policy = Coverage(question)
        policy.prioritize(full, {1: short})
        assert policy.ambiguous is ambiguous
    assert not Coverage('Which compound is called "deep orange"?').unresolved(short, full)


def test_mixed_script_keeps_an_embedded_name_within_title_budget():
    from zim_pro.titles import MAX_TITLES, probes

    names = probes("请核对 Long mineral 的英文名", [(f"term{i}", 1.0) for i in range(25)])
    assert names[0] == "Long mineral" and len(names) <= MAX_TITLES
