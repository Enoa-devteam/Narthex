import json
import re

import pytest
from benchmarks.manual import score, sheet


def case():
    return dict(
        revision="v1",
        fingerprint="exact-run",
        items=[
            dict(case="one", question="</script><img src=x>", answer="a", claims=[{}]),
            dict(case="one", question="b", answer="a", claims=[{}]),
            dict(case="two", question="c", answer="a", claims=[]),
        ],
    )


def reviews():
    return dict(
        fingerprint="exact-run",
        reviewer="Test",
        decisions=[
            dict(answer="pass", uncited=0, claims=["pass"]),
            dict(answer="pass", uncited=0, claims=["fail"]),
            dict(answer="pass", uncited=0, claims=[]),
        ],
    )


def test_offline_review_escapes_untrusted_replay():
    data = case()
    html = sheet(data)
    assert "<img src=x>" not in html
    payload = re.search(r'id="replay">(.*?)</script>', html)[1]
    assert json.loads(payload) == data


def test_uncited_facts_count_against_both_denominators():
    review = reviews()
    review["decisions"][2]["uncited"] = 2
    result = score(case(), review)
    assert result["failed"] == ["one", "two"]
    assert result["claims"] == 4 and result["reviewed_claim_rate"] == 0.25


def test_any_rejected_claim_fails_whole_case():
    result = score(case(), reviews())
    assert result["reviewed_claim_rate"] == 0.5
    assert result["failed"] == ["one"]
    assert result["passed"] == ["two"]


def test_missing_reviewer_or_wrong_session_is_not_a_review():
    for changes in [dict(reviewer=" "), dict(fingerprint="other"), dict(decisions=[])]:
        with pytest.raises(ValueError):
            score(case(), dict(reviews(), **changes))


@pytest.mark.parametrize(
    "patch", [{"answer": ""}, {"claims": []}, {"claims": [""]}, {"claims": ["pending"]}]
)
def test_incomplete_review_is_not_scored(patch):
    review = reviews()
    review["decisions"][0].update(patch)
    with pytest.raises(ValueError):
        score(case(), review)
