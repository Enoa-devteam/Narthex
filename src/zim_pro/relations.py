"""Check the relation in the candidate lead, before considering lexical similarity."""

import re

ORDER = (
    "first second third fourth fifth sixth seventh eighth ninth tenth "
    "eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth "
    "nineteenth twentieth"
).split()
HAN_ORDER = dict(zip("一二三四五六七八九十", map(str, range(1, 11)), strict=True))
HAN_METRIC = {
    "大": "largest",
    "小": "smallest",
    "高": "highest",
    "深": "deepest",
    "长": "longest",
    "長": "longest",
}
# Exclude field names such as 最大深度, which request a measurement, not a ranking.
HAN_RANK = re.compile(
    r"(?:第([一二三四五六七八九十百零两兩\d]+)|最)([大小高深长長])(?!深度|面[积積]|[长長]度|高度|海拔|水深)"
)
HAN_DIRECTION = re.compile(r"(?:位于|位於|坐落于|坐落於|在)([一-龥]{1,16}?)以([东西東西南北])")
ORDINALS = {name: str(i) for i, name in enumerate(ORDER, 1)}
for tens, prefix in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    ORDINALS[prefix[:-1] + "ieth"] = str(tens * 10)
    for digit, name in enumerate(ORDER[:9], 1):
        for separator in (" ", "-"):
            ORDINALS[prefix + separator + name] = str(tens * 10 + digit)
ORDINAL = "|".join(ORDINALS) + r"|\d+(?:st|nd|rd|th)"
RANK = re.compile(
    rf"\b(?:({ORDINAL})[- ]+)?(largest|smallest|highest|deepest|longest|most|least)\b", re.I
)
PLACE = r"[A-Z][\w’'-]*(?: (?:of |the )?[A-Z][\w’'-]*){0,5}"
DIRECTION = re.compile(
    rf"\b(?i:(north(?:east|west)?|south(?:east|west)?|east|west)(?:ern)? of (?:the )?)({PLACE})"
)
PAIR = re.compile(
    rf"\b(?i:between (?:the )?(?:U\.S\. states of )?)({PLACE}) (?i:and (?:the )?)({PLACE})"
)
ZH = re.compile(
    r"([A-Za-z][A-Za-z-]*(?: [A-Z][\w-]*){0,4})\s*(?:以|的)?([东西東西南北])(?:方|侧|側|面)?"
)
POINTS = {"东": "east", "東": "east", "西": "west", "北": "north", "南": "south"}


def ranks(text):
    for n, metric in HAN_RANK.findall(text):
        yield HAN_ORDER.get(n, n or "1"), HAN_METRIC[metric]
    for n, metric in RANK.findall(text.lower()):
        number = ORDINALS.get(n, n[:-2] if n else "1")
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
    for place, direction in HAN_DIRECTION.findall(question):
        if not re.search(
            re.escape(place)
            + r"(?:以|的)?"
            + direction
            + r"(?:方|侧|側|面|部|边|邊|[，。；、的 ]|$)",
            quote,
        ):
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
