"""Resolve an entity using only source text surviving the prompt budget."""

import re

from .clues import REQUEST_DESCRIPTION, consistent, cues
from .titles import literal_subjects

ALIAS = re.compile(r"^(?:other names?|synonyms?|别名|別名|又名)\s*[:：]?\s*", re.I)
REQUEST = re.compile(
    r'[“「《"]([^”」》"\n]{2,80})[”」》"]|(?:known as|called|又名|别称为|'
    r"Latin name)\s*([^?？,，。;；]{2,60})|拉丁名为\s*([a-zA-Z-]{2,60})",
    re.I,
)
STOP = set(
    """what which where when this that with also into from give answer name known
chemical molecular formula compound element symbol identify english called source sources
please using article citation citations description atomic number following provide commonly
find tell often used about reference material substance according popular
unit units elevation area average maximum depth place""".split()
)


def alias_names(cell):
    """Keep line and list boundaries while retaining inline emphasis inside a name."""
    parts = []
    for node in cell.traverse(include_text=True):
        if node.tag == "-text":
            parts.append(node.text())
        elif node.tag in ("li", "br", "div", "p"):
            parts.append("\n")
    lines = ALIAS.sub("", " ".join(parts).strip())
    return [" ".join(s.split()) for s in re.split(r"\n|[,，;；、](?!\d)", lines) if s.strip()]


def profile_records(node, title, section, table, paragraph, text):
    def record(quote, loc, kind):
        return dict(
            subject=title,
            property="name",
            value=title,
            unit="",
            when="",
            qualifier=kind,
            quote=quote,
            locator=dict(section=section, **loc),
            label=kind,
            raw=quote,
        )

    if node.tag == "p" and paragraph < 4:
        intro = text(node)[:480]
        if len(intro) >= 40 and re.match(
            r"(?:in (?:chemistry|physics|mineralogy),? )?"
            r"(?:an? |the (?:atoms of |properties of )?)?" + re.escape(title) + r"s?(?![a-z])",
            intro,
            re.I,
        ):
            # Prefer a complete initial sentence when it proves all cues. Negation
            # elsewhere in the paragraph should not invalidate this shorter claim.
            boundaries = re.finditer(r"(?<=[。!?])|(?<=\.)\s+", intro)
            for index, boundary in enumerate(boundaries):
                if index >= 2:
                    break
                span = intro[: boundary.start()].rstrip()
                if span != intro and len(span) >= 20:
                    yield record(
                        span,
                        dict(kind="paragraph", paragraph=paragraph + 1, start=0, end=len(span)),
                        "lead",
                    )
            yield record(
                intro,
                dict(kind="paragraph", paragraph=paragraph + 1, start=0, end=len(intro)),
                "lead",
            )
    if node.tag == "table" and table == 0:
        for row, tr in enumerate(node.css("tr")[:32], 1):
            first = tr.css_first("th,td")
            if not first or first.css_first("table"):
                continue
            label = text(first)
            if not ALIAS.match(label):
                continue
            col = 1
            if not ALIAS.sub("", label):
                first = first.next
                while first and first.tag != "td":
                    first = first.next
                if not first:
                    continue
                col = 2
                label += " " + text(first)
            if len(label) <= 480:
                fact = record(label, dict(kind="cell", table=1, row=row, column=col), "alias")
                fact["names"] = alias_names(first)
                yield fact


def identity_evidence(question, fact):
    quote = fact["quote"]
    explicit = REQUEST.search(question)
    if (
        REQUEST_DESCRIPTION.search(question)
        and (not explicit or re.search("i recall|i remember|记得|描述", question, re.I))
        and not re.search('[“「《"]', question)
    ):
        return fact["qualifier"] == "lead" and consistent(question, quote, STOP)
    if explicit:
        name = next(s for s in explicit.groups() if s).strip()
        if re.search("Latin name|拉丁名为", question, re.I):
            return fact["qualifier"] == "lead" and bool(
                re.search(
                    r"(?:from\s+(?:Neo-)?Latin|Latin name|拉丁名为)\s*"
                    + re.escape(name)
                    + r"(?![a-z])",
                    quote[:200],
                    re.I,
                )
            )
        if fact["qualifier"] == "alias":
            return any(
                name.casefold() == s.strip().casefold() and name.casefold() in quote.casefold()
                for s in fact["names"]
            )
        return bool(
            re.search(
                r"(?:known as|called|or simply|systematically named|systematic name|又称|又稱|也叫|"
                r"英[语語文](?:名[称稱]?)?\s*[:：]|中文名\s*[:：])\s*"
                + r"(?:the )?"
                + re.escape(name)
                + r"(?=\s*(?:[,./;()，。；（）]|$))",
                quote[:480],
                re.I,
            )
        )
    if fact["qualifier"] != "lead" or any(
        name[:1].isupper() for name in literal_subjects(question)
    ):
        return False
    if fact.get("subject") and fact["subject"].casefold() in question.casefold():
        # A complete direct title alone is not a request to verify a description.
        return False
    return consistent(question, quote, STOP)


def supporting_families(question, fact, records):
    """A literal family in a same-article infobox can complete a description."""
    if fact.get("qualifier") != "lead" or REQUEST.search(question):
        return
    required = cues(question) - STOP
    described = cues(fact["quote"])
    if len(required & described) < 2 or not required - described:
        return
    for field in records:
        if field["property"] != "family" or field["subject"] != fact["subject"]:
            continue
        if required - described <= cues(field["value"]) and consistent(
            question, fact["quote"] + " " + field["value"], STOP
        ):
            yield field


def promote(item, question):
    for fact in item["records"]:
        if fact["property"] != "name":
            continue
        family = next(supporting_families(question, fact, item["records"]), None)
        if family or identity_evidence(question, fact):
            parts = [fact["quote"]]
            if family:
                parts.append(family["quote"])
            item["excerpt"] = "\n".join([*parts, item["excerpt"]])[:2400]
            break
