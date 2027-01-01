from zim_pro.entities import promote
from zim_pro.fields import enrich
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate


def page(title, description, question, n=1):
    html = description + "<table><tr><th>Symbol</th><td>Q</td></tr></table>"
    item = dict(title=title, path=title, edition={"uuid": "v"}, n=n, excerpt="")
    enrich(item, Article(title, title, "text/html", html.encode()))
    promote(item, question)
    return dict(item, body=item["excerpt"])


def test_name_from_actual_alias_only():
    question = 'Which chemical symbol for "River salt"?'
    html = "<table><tr><th>Other names</th><td>River salt</td></tr></table>"
    a = page("Delta", html, question)
    b = page("Beta", html, question, 2)
    result = adjudicate(question, [a], "searched")
    assert [x["property"] for x in result["claims"]] == ["name", "symbol"]
    assert not adjudicate(question, [a, b], "searched")["claims"]
    assert not adjudicate('Symbol of "River"?', [a], "searched")["claims"]
    a["body"] = "Symbol | Q"
    assert not adjudicate(question, [a], "searched")["claims"]


def test_description_and_distractor():
    q = "Which symbol for the bright orange crystalline material?"
    a = page("Example", "<p>Example forms bright orange crystalline flakes in solution.</p>", q)
    b = page("Orange", "<p>Orange only shares one word of this description.</p>", q, 2)
    assert {c["subject"] for c in adjudicate(q, [a, b], "searched")["claims"]} == {"Example"}
    assert not adjudicate(q, [page("Unknown", "", q)], "searched")["claims"]


def test_compound_not_element_and_chinese_alias():
    q = "Symbol of Sodium chloride?"
    pages = [page("Sodium", "", q), page("Sodium chloride", "", q, 2)]
    assert [c["subject"] for c in adjudicate(q, pages, "searched")["claims"]] == ["Sodium chloride"]
    q = "“青石”的化学符号是什么？"
    a = page("甲矿", "<table><tr><td>别名：青石</td></tr></table>", q)
    assert adjudicate(q, [a], "searched")["status"] == "supported"


def test_single_han_subject_after_an_imperative():
    from zim_pro.intent import matches

    assert [word for word, _ in matches("请给出硅的原子序数")] == ["硅"]
    assert [word for word, _ in matches("列出氦的英文名称")] == ["氦"]
    assert not list(matches("请给出金属的分类，列出铁路的历史"))


def test_latin_origin_requires_a_local_relation_not_just_a_dictionary():
    q = "Which element has the Latin name aurum? Give its chemical symbol."
    no = page("Gold", "<p>Gold is a metal. This paragraph mentions aurum in passing.</p>", q)
    assert not adjudicate(q, [no], "searched")["claims"]
    yes = page(
        "Gold",
        "<p>Gold has its name from Latin aurum and occurs naturally. This is not a unit.</p>",
        q,
    )
    assert adjudicate("拉丁名为 aurum 的金属，符号是什么？", [yes], "searched")["claims"]
    assert {c["property"] for c in adjudicate(q, [yes], "searched")["claims"]} == {"name", "symbol"}
