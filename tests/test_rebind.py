import hashlib
from collections import Counter

from benchmarks.bank import PROTOCOL
from benchmarks.rebind import check_trial

from zim_pro.verification import match_claim


def test_rebind_requires_target_field_and_edition():
    edition = dict(uuid="v", date="2025", language="eng")
    book = PROTOCOL["archives"]["en"]["book"]
    expected = dict(
        category="direct", language="en", sources=[["en", "Sample"]], fields={"number": "8"}
    )
    body = "Atomic number | 8"
    record = dict(
        subject="Sample",
        property="atomic_number",
        value="8",
        unit="",
        when="",
        qualifier="",
        locator=dict(kind="cell", row=1, column=2, table=1),
        quote=body,
    )
    page = dict(n=1, title="Sample", path="Sample", edition=edition, body=body, records=[record])
    claim = match_claim(dict(record, n=1), [page])
    source = dict(
        book=book, path="Sample", n=1, body=body, sha256=hashlib.sha256(body.encode()).hexdigest()
    )
    trace = dict(scope=[dict(id=book, **edition)], sources=[source])
    row = dict(
        answer="8 [1]",
        trace=trace,
        verification=dict(claims=[claim]),
        citation_checks=[dict(n=1, valid=True, fragment=claim["fragment_id"])],
    )

    def lookup(book, path):
        return "Sample", [record], edition

    counts = Counter()
    assert not check_trial(expected, row, lookup, counts)
    assert counts["on_target"] == counts["rebound"] == counts["matching_inputs"] == 1
    different = dict(expected, fields={"symbol": "8"})
    assert check_trial(different, row, lookup, counts) == {"unexpected_claim", "missing_evidence"}
    source["body"] = "8"
    assert check_trial(expected, row, lookup, counts) == {
        "input_digest",
        "unreproducible_claim",
        "missing_evidence",
    }
    trace["scope"][0]["uuid"] = "other"
    assert "wrong_edition" in check_trial(expected, row, lookup, counts)
