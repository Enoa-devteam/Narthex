"""Separate years used to identify a subject from years limiting the requested value."""

import re

YEAR = re.compile(r"(?<!\d)(?:1[6-9]|20)\d\d(?!\d)")
WORDS = {
    "founded": "established",
    "established": "established",
    "成立": "established",
    "建立": "established",
    "设立": "established",
    "設立": "established",
    "创建": "established",
    "創建": "established",
    "发现": "discovered",
    "發現": "discovered",
    "发明": "invented",
    "發明": "invented",
    "设计": "designed",
    "設計": "designed",
    "合成": "synthesized",
}
ENG = (
    r"\b(designed|discovered|invented|introduced|synthesized|established|founded)"
    r"(?: at [\w -]{1,50}?)? in\s*$"
)
HAN = "(" + "|".join(k for k in WORDS if not k.isascii()) + ")"


def dates(text, source=False):
    for date in YEAR.finditer(text):
        before = text[: date.start()]
        after = text[date.end() :]
        event = re.search(ENG, before, re.I) or re.search(HAN + r"\s*(?:于|於|在)?\s*$", before)
        if not event:
            event = re.match(r"\s*年\s*(?:正式|首次|被)?" + HAN, after)
        if source and event:
            # A new sentence about another named subject is not evidence for the entry.
            clause = re.split(r"[。！？;；]|\.\s+", before)[-1].strip()
            if clause != before.strip() and not re.match(
                r"^(?:It |This |其|该|該|于|於|在|成立|建立)", clause, re.I
            ):
                event = None
            if re.search(
                r"\b(?:not|never|possibly|reportedly|near|beside|unlike|where|while|although)\b"
                r"|,\s*(?:which|whose|but)\b|(?-i:and|,)\s+(?-i:[A-Z])[\w-]*\s+was\b"
                r"|未曾|并非|並非|未于|附近|毗邻|毗鄰|相邻|相鄰|而另",
                clause,
                re.I,
            ):
                event = None
        key = event[1].casefold() if event else ""
        yield WORDS.get(key, key), date[0]


def attribute_years(question, quote):
    """None means unresolved or contradictory event, not a timeless attribute."""
    requested = list(dates(question))
    if not requested:
        return set()
    observed = set(dates(quote, source=True))
    years = set()
    for action, year in requested:
        if not action:
            years.add(year)
        elif {y for a, y in observed if a == action} != {year}:
            return None
    return years if len(years) <= 1 else None


def event_year(question, quote, year):
    return (
        any(a and y == year for a, y in dates(question))
        and attribute_years(question, quote) is not None
    )
