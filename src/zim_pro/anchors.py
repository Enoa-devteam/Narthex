"""Resolve a citation only against the original archive and a re-extracted passage."""

from .evidence import digest
from .fields import extract, grid
from .library.reader import clean_tree
from .verification import LABELS


def destinations(sources, entries, verdict):
    """Keep link order per source, even when the same page supports several sentences."""
    result = {}
    for entry in entries:
        fragments = {f["fragment_id"]: f for f in entry["fragments"]}
        points = []
        for claim in verdict.get("claims", []) + verdict.get("choices", []):
            if claim["n"] != entry["n"] or claim["source_id"] != entry["source_id"]:
                continue
            f = fragments.get(claim["fragment_id"])
            if f:
                points.append(dict(fragment=f["fragment_id"], locator=f["locator"]))
        order = verdict.get("citation_order", [])
        if order:
            indexed = {p["fragment"]: p for p in points}
            points = [indexed[f] for f in order if f in indexed]
        elif len(points) > 1:
            # P3 stored the sentences but no occurrence list. A translated table
            # can list the same attributes in a different order to the answer.
            by_id = {c["fragment_id"]: c for c in verdict["claims"] + verdict.get("choices", [])}

            def line_number(p, by_id=by_id, entry=entry):
                field = by_id[p["fragment"]]["property"]
                labels = LABELS.get(field, ()) if field != "use" else ("灯丝", "filaments")
                for i, line in enumerate(verdict.get("lines", [])):
                    if f"[{entry['n']}]" in line and any(label in line for label in labels):
                        return i
                return len(verdict.get("lines", []))

            points.sort(key=line_number)
        result[entry["n"]] = dict(
            page=entry["source_id"],
            language=entry["identity"]["language"],
            date=entry["identity"]["date"],
            points=points,
        )
    for source in sources:
        if isinstance(source, dict) and source.get("n") in result:
            source["anchor"] = result[source["n"]]
    return result


def highlight(article, page, fragment):
    """Match the exact digest. Coordinate lookup shares extraction's cleaned logical grid."""
    for field in extract(article, profiles=True)[0]:
        loc = field["locator"]
        if digest([page, loc, field["quote"]]) != fragment:
            continue
        tree = clean_tree(article.content)
        if loc["kind"] == "paragraph":
            node = tree.css("p")[loc["paragraph"] - 1]
        else:
            table = tree.css("table")[loc["table"] - 1]
            nodes = {}
            for row, _ in grid(table, nodes):
                if row == loc["row"]:
                    break
            node = nodes[loc["column"]]
        # A document may already contain arbitrary IDs. Reserve exactly one target.
        for old in tree.css("#narthex-passage"):
            del old.attrs["id"]
        node.attrs["id"] = "narthex-passage"
        node.attrs["style"] = (
            "outline:3px solid #b45309!important;background:#fff0b2!important;"
            "color:#171717!important;scroll-margin-top:25vh"
        )
        return tree.html.encode("utf-8")
    return None
