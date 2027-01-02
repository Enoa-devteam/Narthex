"""Conservative bilingual relation checks on a single cited introduction."""

import re
from itertools import permutations

# Translation vocabulary only. No entries specify an answer or a relation.
TERMS = {
    "澳大拉西亚": "Australasia",
    "澳大拉西亞": "Australasia",
    "东南亚": "Southeast Asia",
    "東南亞": "Southeast Asia",
    "墨西哥": "Mexico",
    "加利福尼亚湾": "Gulf of California",
    "加利福尼亞灣": "Gulf of California",
    "土耳其": "Turkey",
    "日本": "Japan",
    "中国": "China",
    "中國": "China",
    "澳大利亚": "Australia",
    "澳大利亞": "Australia",
    "新西兰": "New Zealand",
    "紐西蘭": "New Zealand",
    "欧洲": "Europe",
    "歐洲": "Europe",
    "亚洲": "Asia",
    "亞洲": "Asia",
    "南美洲": "South America",
    "北美洲": "North America",
    "非洲": "Africa",
    "黑海": "Black Sea",
    "爱琴海": "Aegean Sea",
    "愛琴海": "Aegean Sea",
    "地中海": "Mediterranean Sea",
    "印度洋": "Indian Ocean",
    "大西洋": "Atlantic Ocean",
    "南太平洋": "South Pacific Ocean",
    "北太平洋": "North Pacific Ocean",
    "太平洋": "Pacific Ocean",
    "本州": "Honshu",
    "四国": "Shikoku",
    "四國": "Shikoku",
    "九州": "Kyushu",
    "北海道": "Hokkaido",
    "巴尔干半岛": "Balkans",
    "巴爾幹半島": "Balkans",
    "安纳托利亚": "Anatolia",
    "安納托利亞": "Anatolia",
    "阿拉伯半岛": "Arabian Peninsula",
    "阿拉伯半島": "Arabian Peninsula",
    "奥里诺科河": "Orinoco River",
    "奧里諾科河": "Orinoco River",
    "尼罗河": "Nile River",
    "尼羅河": "Nile River",
    "亚马孙河": "Amazon River",
    "长江": "Yangtze River",
    "長江": "Yangtze River",
    "黄河": "Yellow River",
    "黃河": "Yellow River",
}
KINDS = {
    "水域": r"body of water",
    "海域": r"sea",
    "内海": r"inland sea",
    "內海": r"inland sea",
    "海峡": "strait",
    "海峽": "strait",
    "海湾": r"(?:embayment|bay|gulf|inlet)",
    "海灣": r"(?:embayment|bay|gulf|inlet)",
    "边缘海": "marginal sea",
    "邊緣海": "marginal sea",
    "半岛": "peninsula",
    "半島": "peninsula",
    "流域": r"(?:basin|watershed)",
    "山脉": "mountain range",
    "山脈": "mountain range",
}
PREDICATES = {
    "连接": r"(?:links?|linking|connects?|connecting)",
    "分隔": r"(?:separates?|separating|divides?|dividing)",
    "之间": r"between",
    "排水": r"drained by",
}
TOKEN = re.compile(
    "|".join(sorted(map(re.escape, TERMS), key=len, reverse=True)) + r"|[A-Za-z]+(?: [A-Z][a-z]+)*"
)
MODIFIERS = {"小型": "small", "狭长": "elongated", "狹長": "elongated", "支流": "tributaries"}
DIRECTIONS = {
    "东北部": "northeastern",
    "西北部": "northwestern",
    "东南部": "southeastern",
    "西南部": "southwestern",
    "北部": "northern",
    "东部": "eastern",
    "西部": "western",
    "南部": "southern",
}
NORMAL = str.maketrans({"東": "东", "連": "连", "間": "间", "與": "与"})


def translated_relation(question, quote):
    """Return None when no specialized check applies. Unknown names cannot prove a link."""
    clue = re.split("[。！？]", question)[0].translate(NORMAL)
    ops = [op for op in PREDICATES if op in clue]
    kind = next((x for x in KINDS if clue.endswith(x)), None)
    if not ops or not kind or not re.search(r"[A-Za-z]{3,}", quote):
        return None
    if len(ops) != 1:
        # Split only coordinated constraints, never lists of endpoints.
        parts = re.split(r"[、，](?=连接|分隔|位于|位於)", clue[: -len(kind)])
        if len(parts) != len(ops) or not all(sum(op in part for op in ops) == 1 for part in parts):
            return False
        return all(translated_relation(part + kind, quote) is True for part in parts)
    op = ops[0]
    clue = clue[: -len(kind)]
    # Bind a directional modifier to the same named location.
    for match in TOKEN.finditer(clue):
        suffix = next((s for s in DIRECTIONS if clue[match.end() :].startswith(s)), None)
        if suffix:
            term = TERMS.get(match[0], match[0])
            if not re.search(rf"\b{DIRECTIONS[suffix]} {re.escape(term)}\b", quote, re.I):
                return False
            clue = clue[: match.end()] + clue[match.end() + len(suffix) :]
            break
    names = []
    for m in TOKEN.finditer(clue):
        term = TERMS.get(m[0], m[0])
        if not re.search(rf"\b{re.escape(term)}\b", quote, re.I):
            return False
        names.append((m.start(), term))
    # Leave generic feature pairs to the existing feature-type checks.
    if not names and op == "之间":
        return None
    if any(not re.search(rf"\b{v}\b", quote, re.I) for k, v in MODIFIERS.items() if k in clue):
        return False
    residue = TOKEN.sub("", clue)
    residue = re.sub(
        r"我?记得|我?記得|境内|境內|位于|位於|坐落|小型|狭长|狹長|支流|连接|分隔|之间|排水|[和与及其由的是在，、\s]",
        "",
        residue,
    )
    if residue:
        return False
    if op == "排水":
        group = [n for _, n in names if n.endswith("River")]
    elif op == "之间":
        group = [
            n
            for pos, n in names
            if pos < clue.index(op) and pos >= max(clue.rfind("位于"), clue.rfind("位於"))
        ]
    else:
        group = [n for pos, n in names if pos > clue.index(op)]
        # A contiguous country prefix before a delimited list is contextual.
        trailing = [m for m in TOKEN.finditer(clue) if m.start() > clue.index(op)]
        if (
            op == "分隔"
            and len(group) > 2
            and trailing[0].end() == trailing[1].start()
            and "、" in clue
        ):
            group = group[1:]
    if len(group) != len(set(group)) or len(group) not in ((1,) if op == "排水" else (2, 3)):
        return False
    definition_text = re.sub(r"\([^()]{0,140}\)", " ", quote)
    first, *rest = re.split(r"(?<=[.!?])\s+", definition_text, maxsplit=2)
    definition = re.search(r"\b(?:is|are)\s+(?:an?|the)\s+([^,;.]{1,100})", first, re.I)
    if not definition:
        return False
    head = re.split(
        r"\b(?:of the|in|on|between|near|with|lying|separating|connecting)\b",
        definition[1],
        maxsplit=1,
        flags=re.I,
    )[0]
    if not re.search(rf"\b{KINDS[kind]}\b", head, re.I):
        if not (
            op == "排水" and re.search(rf"\b{KINDS[kind]}\b", first[: definition.start()], re.I)
        ):
            return False
    clauses = [first[definition.start() :]]
    if rest and re.match(r"^It (?:is |lies |links |connects |separates |divides )", rest[0], re.I):
        clauses.append(rest[0])
    for clause in clauses:
        # Do not borrow a neighbour's predicate in a later clause.
        clause = re.split(
            r";|,\s+which\b|\b(?:where|while|but|near|beside|adjacent to|unlike)\b",
            clause,
            maxsplit=1,
            flags=re.I,
        )[0]
        for order in permutations(group):
            words = [r"(?:the )?" + re.escape(x) for x in order]
            if op == "排水":
                sequence = words[0] + (r"\s+and (?:its )?tributaries" if "支流" in clue else "")
            elif len(words) == 3:
                sequence = words[0] + r"\s*,\s*" + words[1] + r"\s*,?\s+and " + words[2]
            else:
                sep = {"连接": "and|to|with", "分隔": "and|from", "之间": "and"}[op]
                sequence = words[0] + rf"\s+(?:{sep})\s+" + words[1]
            predicate = rf"\b{PREDICATES[op]}\s+{sequence}\b"
            if op in ("连接", "分隔"):
                # Keep the predicate attached to the defined feature or an immediate pronoun.
                predicate = rf"(?:^It (?:is )?|\b{KINDS[kind]}\s+(?:(?:that|which) )?){predicate}"
            if re.search(predicate, clause, re.I):
                return True
    return False


PROPER = re.compile(r"\b[A-Z][\w’’-]*\b")


def linked_names(question, quote):
    """For an English gerund, verify endpoint roles before folding the verb form."""
    match = re.search(r"\b(connecting|separating)\b", question, re.I)
    if not match:
        return True
    separated = match[1].casefold() == "separating"
    verb = r"separat(?:es|ing)" if separated else r"connect(?:s|ing)"
    tail = re.split(r"[.!?;]", question[match.end() :], maxsplit=1)[0]
    join = r"from" if separated else r"with|to"
    if not re.search(rf"\b(?:{join})\b", tail, re.I):
        join = "and"
    parts = re.split(rf"\s+(?:{join})\s+", tail, maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return False
    groups = [set(PROPER.findall(part)) for part in parts]
    if not all(groups):
        return False
    # Parenthetical locations are not endpoints. Stay within one predicate.
    body = re.sub(r"\([^()]{0,130}\)", " ", quote)
    for sentence in re.split(r"[.!?;]", body):
        candidate = re.search(rf"\b{verb}\b", sentence, re.I)
        if not candidate:
            continue
        prefix = sentence[: candidate.start()].strip()
        if not re.fullmatch(r"It", prefix, re.I):
            if not re.search(r"\b(?:is|are)\b", prefix, re.I) or re.search(
                r"\b(?:near|beside|where|while|but)\b|,\s*which\b", prefix, re.I
            ):
                continue
        clause = re.split(
            r",\s+(?:which|where|while|but)\b|\b(?:near|beside)\b",
            sentence[candidate.end() :],
            maxsplit=1,
            flags=re.I,
        )[0]
        sides = re.split(rf"\s+(?:{join})\s+", clause, maxsplit=1, flags=re.I)
        if len(sides) == 2:
            left, right = (set(PROPER.findall(side)) for side in sides)
            if (groups[0] <= left and groups[1] <= right) or (
                groups[1] <= left and groups[0] <= right
            ):
                return True
    return False
