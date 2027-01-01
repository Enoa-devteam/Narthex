from zim_pro.fields import extract
from zim_pro.library.reader import Article
from zim_pro.records import compare, search_subject
from zim_pro.verification import match_claim

Q = "对照甲乙两份台账中关于青竹批次的记录，是否一致？"


def page(n, text):
    title = "台账" + ("甲" if n == 1 else "乙")
    a = Article(title, title, "text/html", f"<p>{title}。{text}。</p>".encode())
    facts, _ = extract(a)
    return dict(title=title, n=n, path=title, body=text, edition=dict(uuid="local"), records=facts)


def test_two_records_and_source_dedup():
    a = page(1, "青竹批次的登记值为 14")
    b = page(2, "青竹批次的登记值为 15")
    assert search_subject(Q) == "青竹批次"
    result = compare(Q, [a, b, a], "searched", match_claim)
    assert result["status"] == "conflict"
    assert result["independent_sources"] == len(result["citation_order"]) == 2
    assert "14 [1]" in result["lines"][0] and "15 [2]" in result["lines"][1]
    assert compare(Q, [a, a], "searched", match_claim)["status"] == "partial"
    b["body"] = ""
    assert compare(Q, [a, b], "searched", match_claim)["status"] == "partial"


def test_scope_and_date():
    a = page(1, "2024年青竹批次的数量（净重）为10 kg")
    b = page(2, "2024年青竹批次的数量（净重）为10.0 kg")
    assert compare(Q, [a, b], "searched", match_claim)["status"] == "supported"
    for text in [
        "2025年青竹批次的数量（净重）为10 kg",
        "2024年青竹批次的数量（净重）为10 g",
        "2024年青竹批次的数量（毛重）为10 kg",
        "其他批次的数量为10 kg",
    ]:
        assert compare(Q, [a, page(2, text)], "searched", match_claim)["status"] == "partial"
    assert compare(Q, [a, b], "incomplete", match_claim)["status"] == "incomplete"


def test_multiple_in_one_document():
    a = page(1, "青竹批次的读数为5。青竹批次的读数为7")
    assert len(compare(Q, [a], "searched", match_claim)["claims"]) == 2
    assert compare(Q, [a], "searched", match_claim)["status"] == "partial"
    assert compare(Q, [a], "service_error", match_claim) is None
