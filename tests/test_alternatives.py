from zim_pro.anchors import destinations
from zim_pro.coverage import Coverage
from zim_pro.fields import enrich
from zim_pro.guard import render
from zim_pro.library.reader import Article
from zim_pro.verification import adjudicate

Q = "I recall a glacial lake in northern England. Identify its English name and elevation."


def page(n, title, place):
    p = dict(n=n, title=title, path=title, edition=dict(uuid="a"), excerpt="")
    html = (
        f"<p>{title} is a glacial lake in northern England. It lies near {place}.</p>"
        '<table class="infobox"><tr><th>Elevation</th><td>40 m</td></tr></table>'
    )
    enrich(p, Article(title, title, "text/html", html.encode()))
    p["body"] = (
        p["excerpt"] + f"{title} is a glacial lake in northern England. It lies near {place}."
    )
    return p


def test_two_places():
    pages = [page(1, "Lake A", "York"), page(2, "Lake B", "Durham")]
    result = adjudicate(Q, pages, "searched")
    assert result["clarification"] and not result["claims"]
    s = render(Q, result, Coverage(Q))
    assert "Which name" in s and "York" in s and "Durham" in s
    assert "40 m" not in s and "[1]" in s and "[2]" in s
    entries = [
        dict(
            n=p["n"],
            source_id=p["source_id"],
            identity=dict(language="en", date="now"),
            fragments=[dict(fragment_id=p["fragment_id"], locator={"kind": "paragraph"})],
        )
        for p in result["choices"]
    ]
    assert all(a["points"] for a in destinations([], entries, result).values())
    assert not adjudicate(Q, pages, "incomplete").get("choices")
    pages[1]["body"] = "Elevation | 40 m"
    assert adjudicate(Q, pages, "searched")["status"] == "supported"


def test_duplicate_and_no_hits():
    pages = [page(1, "Lake A", "York"), page(2, "Lake A", "York")]
    assert not adjudicate(Q, pages, "searched").get("choices")
    assert not adjudicate(Q, [], "no_hits").get("choices")


def test_zh():
    pages = [page(1, "Alpha", "York"), page(2, "Beta", "Durham")]
    for p in pages:
        name = p["title"]
        html = f"<p>{name} is a white crystalline powder used as a standard.</p>"
        enrich(p, Article(name, name, "text/html", html.encode()))
        p["body"] = html
    result = adjudicate("记得是白色晶体粉末，元素符号是什么？", pages, "searched")
    assert "请补充" in result["lines"][0]


def test_neighbour_does_not_replace_named_subject():
    q = "What is the elevation range of Blue-Green Basin? Include both endpoints and the unit."
    target = page(1, "Blue-Green Basin", "York")
    neighbour = page(2, "Other", "York")
    html = "<p>Other is a range in Blue-Green Basin. It includes both endpoints of the basin.</p>"
    enrich(neighbour, Article("Other", "Other", "text/html", html.encode()))
    neighbour["body"] = html
    target["excerpt"] = ""
    html = '<table class="infobox"><tr><th>Elevation</th><td>125–210 m</td></tr></table>'
    enrich(target, Article(target["path"], target["title"], "text/html", html.encode()))
    target["body"] = target["excerpt"]
    result = adjudicate(q, [neighbour, target], "searched")
    assert [c["value"] for c in result["claims"]] == ["125–210"]
