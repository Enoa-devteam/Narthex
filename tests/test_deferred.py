from zim_pro.coverage import Coverage
from zim_pro.library.reader import Article
from zim_pro.reread import prioritize
from zim_pro.verification import adjudicate


def item(name, detail):
    html = (
        f"<p>{name} is a mountain in {detail} near the river.</p>"
        '<table class="infobox"><tr><th>Elevation</th><td>250 m</td></tr></table>'
    )
    return dict(
        title=name, article=Article(name, name, "text/html", html.encode()), excerpt="other"
    )


def test_one_unverified_reserve():
    q = "I recall a mountain in Ashton near Oxford and York with lavender. Give elevation."
    ranked = prioritize(
        [
            item("Dry", "North Valley"),
            item("Hill", "Oxford near York"),
            item("Green", "Ashton near Oxford and York"),
        ],
        Coverage(q),
        None,
        2400,
    )
    assert ranked[0]["title"] == "Green"
    assert sum(bool(r.get("_reserved")) for r in ranked) == 1
    p = ranked[0]
    assert not p["_proof"] and "Elevation | 250 m" in p["excerpt"]
    page = dict(p, n=1, edition=dict(uuid="a"), path="Green", body=p["excerpt"])
    assert not adjudicate(q, [page], "searched")["claims"]


def test_generic_or_too_long():
    for terms in ("north mountain river valley", "Ashton Oxford"):
        p = item("Gray", terms)
        prioritize(
            [p], Coverage("I recall a mountain in Cambridge. Give elevation."), None, 20, [terms]
        )
        assert not p.get("_reserved")


def test_verified_first():
    q = "I recall a mountain in Ashton near Oxford and York. Give elevation."
    ranked = prioritize(
        [item("Green", "Ashton near Oxford"), item("Full", "Ashton near Oxford and York")],
        Coverage(q),
        None,
        2400,
    )
    assert ranked[0]["title"] == "Full" and ranked[0]["_proof"] == 2
