from copy import deepcopy

from benchmarks.review import trial_flags


def test_citation_and_scope_require_the_actual_input_and_matching_fragment():
    case = dict(category="direct", scope=["en"], fields={"number": "79"}, sources=[["en", "Gold"]])
    books = {"en": {"book": "chem"}}
    source = dict(n=1, book="chem", path="Gold")
    row = dict(
        answer="79 [1].",
        read=[["chem", "Gold"]],
        sources=[source],
        trace=dict(sources=[source]),
        citation_checks=[dict(n=1, fragment="f", valid=True)],
        verification=dict(status="supported", claims=[dict(n=1, fragment_id="f")]),
    )
    assert not trial_flags(case, row, books)
    altered = deepcopy(row)
    altered["citation_checks"][0]["fragment"] = "x"
    assert "unbound_claim" in trial_flags(case, altered, books)
    altered["trace"]["sources"] = [dict(source, book="other")]
    assert {"missing_source", "outside_scope", "source_mismatch"} <= trial_flags(
        case, altered, books
    )
    altered["answer"] = "79 [1] [1]."
    assert "broken_link" in trial_flags(case, altered, books)


def test_failed_negatives_are_not_refusals():
    case = dict(category="absent", scope=[], fields={}, sources=[])
    assert trial_flags(case, dict(failure="timeout"), {}) == {"request_failed", "not_refused"}
    assert not trial_flags(case, dict(verification=dict(status="insufficient")), {})
