"""Check the relation in the candidate lead, before considering lexical similarity."""

import re

ORDER = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
ORDINAL = "|".join(ORDER) + r"|\d+(?:st|nd|rd|th)"
RANK = re.compile(
    rf"\b(?:({ORDINAL})[- ]+)?(largest|smallest|highest|deepest|longest|most|least)\b", re.I
)
PLACE = r"[A-Z][\w’'-]*(?: (?:of |the )?[A-Z][\w’'-]*){0,5}"
DIRECTION = re.compile(rf"\b(?i:(north|south|east|west)(?:ern)? of (?:the )?)({PLACE})")
PAIR = re.compile(rf"\b(?i:between (?:the )?)({PLACE}) (?i:and (?:the )?)({PLACE})")
ZH = re.compile(
    r"([A-Za-z][A-Za-z-]*(?: [A-Z][\w-]*){0,4})\s*(?:以|的)?([东西東西南北])(?:方|侧|側|面)?"
)
POINTS = {"东": "east", "東": "east", "西": "west", "北": "north", "南": "south"}


def ranks(text):
    for n, metric in RANK.findall(text.lower()):
        number = str(ORDER.index(n) + 1) if n in ORDER else n[:-2] if n else "1"
        yield number, metric


def related(question, quote):
    requested = set(ranks(question))
    provided = set(ranks(quote))
    if not requested <= provided:
        return False
    # Do not transfer a comparator's rank to the article's subject.
    for _, metric in requested:
        if any(m == metric and (n, m) not in requested for n, m in provided):
            return False
    needed = [(d.lower(), p) for d, p in DIRECTION.findall(question)]
    needed.extend((POINTS[d], p) for p, d in ZH.findall(question))
    for direction, place in needed:
        pattern = rf"\b{direction}(?:ern)? of (?:the )?{re.escape(place)}\b"
        if not re.search(pattern, quote, re.I):
            return False
    for first, second in PAIR.findall(question):
        if not any(
            {a.casefold(), b.casefold()} == {first.casefold(), second.casefold()}
            for a, b in PAIR.findall(quote)
        ):
            return False
    return True
