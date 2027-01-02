"""Closed grammar for named landform constraints in a single defining sentence."""

import re

from .waterways import TERMS

# Only canonical translations may participate in proof. Fuzzy retrieval variants
# and generated names cannot be used here.
PLACES = {
    **TERMS,
    "加拿大": "Canada",
    "美国": "United States",
    "美國": "United States",
    "库特尼国家公园": "Kootenay National Park",
    "庫特尼國家公園": "Kootenay National Park",
    "红土山口": "Red Earth Pass",
    "紅土山口": "Red Earth Pass",
    "朱砂山口": "Vermilion Pass",
    "亚利桑那州": "Arizona",
    "亞利桑那州": "Arizona",
    "亚瓦派县": "Yavapai County",
    "杜松山脉": "Juniper Mountains",
    "圣玛丽亚山脉": "Santa Maria Mountains",
    "奥地利": "Austria",
    "奧地利": "Austria",
    "高陶恩山脉": "Hohe Tauern",
    "威尼斯峰群": "Venediger Group",
    "齐勒河谷阿尔卑斯山": "Zillertal Alps",
    "委内瑞拉": "Venezuela",
    "马拉开波湖流域": "Lake Maracaibo basin",
    "奥里诺科河流域": "Orinoco basin",
    "亚马孙河流域": "Amazon basin",
    "尼罗河流域": "Nile basin",
    "长江流域": "Yangtze basin",
}
KINDS = {
    "边境山口": r"border pass",
    "山口": r"(?:mountain |border )?pass",
    "山脉": "mountain range",
    "山脈": "mountain range",
    "鞍部": "saddle",
    "盆地": "basin",
    "高原": "plateau",
}
DIRECTIONS = {"西端": "western", "东端": "eastern", "北端": "northern", "南端": "southern"}
PLACE = re.compile(
    "|".join(map(re.escape, sorted(PLACES, key=len, reverse=True)))
    + r"|[A-Za-z][\w'-]*(?: [A-Z][\w'-]*){0,4}"
)


def tokens(text):
    names = []
    while text:
        m = PLACE.match(text)
        if not m:
            return None
        names.append(PLACES.get(m[0], m[0]))
        text = text[m.end() :].strip()
    return names


def grouped_predicates(question, quote):
    """Bind two coordinated predicates to the same range in the lead."""
    verbs = r"(?:separating|connecting)"
    parts = re.split(rf"(?:,\s*| and )(?={verbs} )", question, flags=re.I)
    if len(parts) != 2 or not all(re.search(rf"\b{verbs}\b", part, re.I) for part in parts):
        return None
    if not re.search(rf"\bon the range {verbs} ", parts[0], re.I):
        return None
    request = re.split(r"[.!?;]", question, maxsplit=1)[0]
    definition = re.sub(r"\s*\([^()]{1,90}\)", "", quote)
    sentences = re.split(r"[.!?;]\s*", definition, maxsplit=2)
    if len(sentences) < 2 or not re.match(r"It lies on the range ", sentences[1]):
        return False

    def groups(text):
        start = re.search(rf"\bon the range (?={verbs} )", text, re.I)
        if not start:
            return []
        return sorted(
            " ".join(part.casefold().split())
            for part in re.split(rf"(?:,\s*| and )(?={verbs} )", text[start.end() :], flags=re.I)
        )

    expected = groups(request)
    return len(expected) == 2 and expected == groups(sentences[1])


def alternate(question, quote):
    """Accept a second name only when it shares the head's defining verb."""
    match = re.search(r"\balso named ([A-Z][\w'-]*(?: [A-Z][\w'-]*){0,4})\b", question)
    if not match:
        return None
    return bool(
        re.match(r"(?:The )?[\w’' -]{1,70} or " + re.escape(match[1]) + r" (?:is|are)\b", quote)
    )


def landform(question, quote):
    clue = re.split("[。！？]", question)[0].replace("之間", "之间").replace("連接", "连接")
    kind = next((k for k in KINDS if clue.endswith(k)), None)
    if not kind or not re.search("之间|连接", clue) or not re.search("[a-zA-Z]", quote):
        return None
    clue = re.sub(r"^我?[记記]得(?:是)?", "", clue[: -len(kind)]).removesuffix("的")
    # Preserve group boundaries. Every term must be recognized, including qualifiers.
    link = re.fullmatch(r"(.*?)(?:位于|位於|在)(.+?)[和与與](.+?)之间", clue)
    verb = r"between"
    join = "and"
    if not link:
        link = re.fullmatch(r"(.*?)连接(.+?)[和与與](.+)", clue)
        verb = r"(?:connecting|that connects)"
        join = r"(?:and|to|with)"
    if not link:
        return None
    prefix, first, second = link.groups()
    direction = next((d for d in DIRECTIONS if prefix.endswith(d)), None)
    context = tokens(prefix.removesuffix(direction or ""))
    a, b = tokens(first), tokens(second)
    if context is None or not a or not b or len(a) != 1 or len(b) != 1 or a == b:
        return False
    # Only use predicates of the lead subject. Do not borrow a neighbour's relation.
    sentence = re.split(r"[;.!?]", quote, maxsplit=1)[0]
    definition = re.search(r"\b(?:is|are) (?:an?|the) (.+)", sentence, re.I)
    if not definition:
        return False
    body = re.split(
        r"\b(?:near|beside|where|while|but|which|unlike|adjacent)\b",
        definition[1],
        maxsplit=1,
        flags=re.I,
    )[0]
    if not re.match(rf"(?:small |high )?{KINDS[kind]}\b", body, re.I):
        if not (kind == "山口" and re.match(r"(?:The )?[\w -]+ Pass is a gap\b", sentence)):
            return False
    if any(not re.search(rf"\b{re.escape(x)}\b", body, re.I) for x in context):
        return False
    if direction and (
        not context
        or not re.search(
            rf"\b{DIRECTIONS[direction]} end of (?:the )?{re.escape(context[-1])}\b", body, re.I
        )
    ):
        return False
    head = rf"\b{verb} (?:the )?"
    for x, y in [(a[0], b[0]), (b[0], a[0])]:
        match = re.search(
            head + re.escape(x) + rf" {join} (?:the )?(?:adjoining )?" + re.escape(y) + r"\b",
            body,
            re.I,
        )
        if match and not re.search(
            r"\b(?:with|containing|includes|has|through|beside|another|is|are)\b",
            body[: match.start()],
            re.I,
        ):
            return True
    return False
