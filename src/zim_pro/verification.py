"""Build claims from local observations, never from a model's citation numbers."""

import hashlib
import json
import re
from collections import defaultdict

from .clues import REQUEST_DESCRIPTION
from .coverage import FILAMENT, PAIR
from .entities import REQUEST, identity_evidence, supporting_families
from .equivalence import comparable, composition_only
from .event_dates import YEAR, attribute_years
from .event_dates import event_year as event_year
from .intent import NAMES, analyse, matches
from .scope_review import all_requested, compare_area
from .variants import clarification, selection

LABELS = {
    "formula": ("化学式", "chemical formula"),
    "atomic_number": ("原子序数", "atomic number"),
    "symbol": ("化学符号", "chemical symbol"),
    "group": ("族号", "group"),
    "period": ("周期", "period"),
    "melting_point": ("熔点", "melting point"),
    "boiling_point": ("沸点", "boiling point"),
    "mass": ("原子量", "atomic mass"),
    "elevation": ("海拔", "elevation"),
    "area": ("面积", "area"),
    "mean_depth": ("平均深度", "average depth"),
    "max_depth": ("最大深度", "maximum depth"),
    "density": ("密度", "density"),
    "date": ("日期", "date"),
    "use": ("用途", "use"),
    "name": ("名称", "name"),
    "family": ("元素类别", "element family"),
}
FAMILY_ZH = {
    "halogens": "卤素",
    "noble gases": "稀有气体",
    "alkali metals": "碱金属",
    "alkaline earth metals": "碱土金属",
    "lanthanides": "镧系元素",
    "actinides": "锕系元素",
    "chalcogens": "氧族元素",
}
KEYS = ("subject", "property", "value", "unit", "when", "qualifier")
NEGATED = re.compile(r"并非|不是|并不|未证实|不确定|\b(?:not|never|uncertain|possibly)\b", re.I)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def source_id(page):
    return digest({**page["edition"], "path": page["path"]})


def match_claim(claim, pages):
    """A proposed claim must exactly match a trusted field in the body actually supplied."""
    n = claim.get("n")
    if type(n) is not int or n < 1:
        return None
    page = next((p for p in pages if p["n"] == n), None)
    if not page or not page["edition"].get("uuid") or not claim.get("value"):
        return None
    bound = [f for f in page["records"] if f["quote"] in page["body"]][:12]
    for fact in bound:
        if fact.get("ambiguous_subject"):
            continue
        if any(fact.get(k, "") != claim.get(k, "") for k in KEYS):
            continue
        quote = fact.get("quote", "")
        if not quote or quote not in page["body"] or NEGATED.search(quote):
            continue
        if (
            claim.get("quote", quote) != quote
            or not fact.get("locator")
            or claim.get("locator", fact["locator"]) != fact["locator"]
            or claim.get("source_id", source_id(page)) != source_id(page)
        ):
            continue
        if fact["subject"] != page["title"] and fact["subject"] not in quote:
            continue
        identity = source_id(page)
        if claim.get("fragment_id", digest([identity, fact["locator"], quote])) != digest(
            [identity, fact["locator"], quote]
        ):
            continue
        return {
            **{k: fact.get(k, "") for k in KEYS},
            "n": n,
            "source_id": identity,
            "fragment_id": digest([identity, fact["locator"], quote]),
            "status": "supported",
        }
    return None


def validate(claims, pages, declared_sources=None):
    verified = [match_claim(c, pages) for c in claims]
    supported = [c for c in verified if c]
    count = len({c["source_id"] for c in supported})
    return dict(
        claims=supported,
        rejected=len(claims) - len(supported),
        independent_sources=count,
        valid=bool(supported) and all(verified) and declared_sources in (None, count),
    )


def retrieval_state(searches, *, capped=False, interrupted=False):
    if interrupted or capped:
        return "incomplete"
    if not searches:
        return "not_searched"
    failures = sum(s["mode"] in {"unreadable", "failed"} for s in searches)
    if failures:
        return "service_error" if failures == len(searches) else "incomplete"
    return "searched" if any(s["hits"] for s in searches) else "no_hits"


def paired_titles(question, pages):
    """The user can request two named articles. Do not infer a translation."""
    if not PAIR.search(question):
        return None
    pair = re.search(
        r"(?:条目|條目)\s*([^，。？！]{1,64}?)\s*(?:和|与|與)\s*([^，。？！]{1,64}?)\s*(?:中|的)",
        question,
    )
    if not pair:
        return None
    result = {}
    for page in pages:
        language = page["edition"].get("language", "")
        name = pair[1] if language in {"zho", "zh", "chi", "cmn"} else pair[2]
        if page["title"].casefold() == name.strip().casefold():
            result[page["n"]] = (page["title"], None)
    return result


def subjects(question, title):
    """Map titles to a local alias set, never use model suggestions as proof."""
    for group in NAMES:
        if title.casefold() in {name.casefold() for name in group}:
            return group
    return (title,)


def mentions(text, name):
    if not name:
        return False
    if name.isascii():
        return bool(re.search(r"(?<![a-z])" + re.escape(name) + r"(?![a-z])", text, re.I))
    return name in text


def alternatives(question, pages, candidates, zh):
    """Show competing identities without claiming the requested measurement."""
    options = {}
    for page in pages:
        n = page["n"]
        if n not in candidates:
            continue
        title, proof = candidates[n]
        if not proof or not re.fullmatch(r"[\w][\w .,()’'·-]{0,99}", title):
            continue
        key = title.casefold()
        if key in options:
            continue
        if any(tag not in page["body"] for tag in re.findall(r"[A-Z]{2,}-\d{3,}", question)):
            continue
        # Only quote a short, complete location statement from the same bound lead.
        detail = ""
        for fact in page["records"]:
            if (
                fact["property"] != "name"
                or fact["subject"] != title
                or fact.get("qualifier") != "lead"
                or not identity_evidence(question, fact)
            ):
                continue
            match = re.search(
                r"(?:^|(?<=\. ))((?:It|The (?:district|town|lake|mountain|village)) "
                r"(?:lies|is situated|is located) [\w ’',-]{4,100}\.)",
                fact["quote"],
            )
            if not match or re.search(r"\d", match[1]):
                continue
            if bound := match_claim(dict(fact, n=n), pages):
                proof = bound
                detail = " “" + match[1] + "”"
                break
        options[key] = (proof, f"{title}{detail} [{n}]")
        if len(options) >= 4:
            break
    if len(options) < 2:
        return
    prompt = (
        "有多个条目符合描述。请补充具体名称、所在地区或邻近地标，以便区分。"
        if zh
        else "Several articles match. Which name, region or nearby landmark did you mean?"
    )
    return dict(
        status="insufficient",
        search="searched",
        claims=[],
        independent_sources=0,
        clarification=True,
        choices=[p for p, _ in options.values()],
        lines=[prompt, *[s for _, s in options.values()]],
    )


def observations(question, pages, wanted, competing=None):
    from .measurements import condition_matches

    fuzzy = bool(FILAMENT.search(question))
    named = {group for _, group in matches(question)}
    property_names = {s.casefold() for variants in LABELS.values() for s in variants}
    candidates = {}
    families = {}
    for page in pages:
        title = page["title"]
        if not title or title.casefold() in property_names or fuzzy:
            continue
        if (
            len(title) > 1
            and mentions(question, title)
            and title.casefold() not in ("element", "compound")
        ):
            candidates[page["n"]] = (title, None)
        for fact in page["records"]:
            if fact["property"] != "name" or fact["subject"] != title:
                continue
            n = page["n"]
            proof = match_claim(dict(fact, n=n), pages)
            if not proof:
                continue
            if identity_evidence(question, fact):
                if (
                    fact.get("qualifier") == "lead"
                    and attribute_years(question, fact["quote"]) is None
                ):
                    continue
                candidates[n] = (title, proof)
                break
            for family in supporting_families(question, fact, page["records"]):
                if bound := match_claim(dict(family, n=n), pages):
                    candidates[n] = (title, proof)
                    families[n] = bound
                    break
            if n in families:
                break
    # A contextual mention in a neighbouring lead cannot displace a directly
    # named article. Alias and description questions still need identity proof.
    if not (fuzzy or REQUEST.search(question) or REQUEST_DESCRIPTION.search(question)):
        direct = {
            n: (t, None)
            for n, (t, _) in candidates.items()
            if len(t) > 1
            and t.casefold() not in ("element", "compound")
            and re.search(
                r"\b(?:of|for)\s+(?:the\s+)?" + re.escape(t) + r"\s*(?:[?？.,，。]|$)",
                question,
                re.I,
            )
        }
        if direct:
            candidates = direct
    verified = {n: (t, c) for n, (t, c) in candidates.items() if c}
    if (
        not verified
        and not fuzzy
        and REQUEST_DESCRIPTION.search(question)
        and not REQUEST.search(question)
    ):
        return
    pair = paired_titles(question, pages)
    if pair is not None:
        if not pair:
            return
        candidates = pair
    elif verified or (not fuzzy and REQUEST.search(question)):
        candidates = verified or {
            n: (t, c)
            for n, (t, c) in candidates.items()
            if t.casefold() in {s.casefold() for s in REQUEST.search(question).groups() if s}
        }
        if len({t.casefold() for t, _ in candidates.values()}) != 1:
            if competing is not None:
                competing.update(verified)
            return
    else:
        candidates = {
            n: (t, c) for n, (t, c) in candidates.items() if subjects(question, t) not in NAMES
        }
        if len(candidates) > 1:
            titles = {t.casefold() for t, _ in candidates.values()}
            longest = max(titles, key=len)
            if not all(t in longest for t in titles):
                return
            candidates = {n: (t, c) for n, (t, c) in candidates.items() if t.casefold() == longest}
    for page in pages:
        aliases = subjects(question, page["title"])
        if candidates and page["n"] not in candidates:
            continue
        if (not candidates and named and aliases not in named) or page[
            "title"
        ].casefold() in property_names:
            continue
        body = page["body"]
        if not page["edition"].get("uuid") or not body:
            continue
        if re.search(r"[\[\]<>\n]", page["title"]):
            continue
        if any(tag not in body for tag in re.findall(r"[A-Z]{2,}-\d{3,}", question)):
            continue
        if fuzzy:
            # Require the same named article to actually describe the use.
            use = re.search(
                r"incandescent (?:light )?(?:bulb )?filaments?|[燈灯]泡[燈灯][絲丝]", body, re.I
            )
            if (
                not use
                or use.end() > 600
                or len(aliases) == 1
                or NEGATED.search(body[max(0, use.start() - 40) : use.end()])
            ):
                continue
            identity = source_id(page)
            yield dict(
                subject=page["title"],
                property="use",
                value="lamp filament",
                unit="",
                when="",
                qualifier="",
                n=page["n"],
                source_id=identity,
                fragment_id=digest([identity, {"kind": "article", "offset": 0}, body[:600]]),
                status="supported",
            )
        elif candidates:
            proof = candidates[page["n"]][1]
            if proof:
                yield proof
                if page["n"] in families:
                    yield families[page["n"]]
        elif (aliases in NAMES and not named) or not any(mentions(question, s) for s in aliases):
            continue
        years = YEAR.findall(question)
        if years and candidates and "date" not in wanted:
            proof = candidates[page["n"]][1]
            if proof and proof.get("qualifier") == "lead":
                intro = next(
                    (
                        f["quote"]
                        for f in page["records"]
                        if f["property"] == "name"
                        and digest([proof["source_id"], f["locator"], f["quote"]])
                        == proof["fragment_id"]
                    ),
                    "",
                )
                years = attribute_years(question, intro)
                if years is None:
                    continue
        if len(set(years)) > 1:
            continue
        selected = selection(question, page["records"])
        for fact in page["records"]:
            if selected is not None and (not selected or fact.get("variant") != selected):
                continue
            if years and not any(fact.get("when", "").startswith(year) for year in years):
                continue
            if (
                fact["property"] == "name"
                or fact["property"] not in wanted
                or not condition_matches(question, fact)
                or fact["subject"] != page["title"]
            ):
                continue
            if fact["locator"].get("kind") == "paragraph":
                # Mentions in a comparison paragraph need a second, explicit subject check.
                if not any(mentions(fact["quote"], s) for s in aliases):
                    continue
            checked = match_claim(dict(fact, n=page["n"]), pages)
            if checked:
                yield checked


def adjudicate(question, pages, state, *, missing=()):
    intent = analyse(question, [])
    zh = intent.answer_language == "zh"
    wanted = {k for k in intent.fields if k in LABELS}
    # A common noun inside a complete multi-word entity name is not an
    # additional request for a periodic table attribute.
    if "group" in wanted:
        outside = question
        for page in pages:
            name = page["title"]
            if re.fullmatch(r"[\w -]+ group", name, re.I) and mentions(question, name):
                outside = re.sub(
                    r"(?<![a-z])" + re.escape(name) + r"(?![a-z])", " ", outside, flags=re.I
                )
        if "group" not in analyse(outside, []).fields:
            wanted.discard("group")
    if FILAMENT.search(question):
        wanted.discard("melting_point")
        wanted.add("use")
    if wanted - {"name"}:
        wanted.discard("name")  # the subject is included on every verified field
    if (
        not wanted
        and state == "searched"
        and not re.search(r"行动|行動|operation|会议|會議|meeting", question, re.I)
    ):
        return None  # general questions can still offer an explicitly attributed quotation
    claims = {}
    competing = {}
    if state in ("searched", "incomplete"):
        for c in observations(question, pages, wanted, competing):
            key = (c["source_id"], *(c[k] for k in KEYS))
            claims.setdefault(key, c)
    claims = list(claims.values())
    if any(c["property"] == "area" and all_requested(question, [c]) for c in claims):
        claims = [c for c in claims if c["property"] != "area" or all_requested(question, [c])]
    values = defaultdict(list)
    covered = set()
    by_number = {p["n"]: p for p in pages}
    pair = paired_titles(question, pages)
    for c in claims:
        lang = by_number[c["n"]]["edition"].get("language", "")
        covered.add((c["property"], lang))
        values[("paired" if pair else subjects(question, c["subject"])), c["property"]].append(c)
    gap = wanted - {c["property"] for c in claims}
    if PAIR.search(question):
        for k in wanted:
            if not all(
                any((k, code) in covered for code in codes)
                for codes in (("zh", "zho", "chi", "cmn"), ("en", "eng"))
            ):
                gap.add(k)
    status = "insufficient"
    if state in ("no_hits", "incomplete", "service_error", "not_searched"):
        status = state
    elif claims:
        status = "partial" if gap or missing else "supported"
    composition = any(composition_only(group) for group in values.values())
    if composition and status == "supported":
        status = "partial"
    assessments = set()
    for group in values.values():
        review = compare_area(group)
        if review:
            assessments.add(review)
            if review == "contradiction":
                status = "conflict"
            elif status == "supported" and not all_requested(question, group):
                status = "partial"
        elif len({comparable(c) for c in group}) > 1:
            status = "conflict"
    if not claims:
        if competing and state == "searched" and not missing:
            if result := alternatives(question, pages, competing, zh):
                return dict(result, missing=sorted(gap))
        return dict(
            status=status,
            claims=[],
            search=state,
            independent_sources=0,
            missing=sorted(gap),
            lines=clarification(question, pages, wanted, zh) if state == "searched" else [],
        )
    citations = defaultdict(dict)
    for c in claims:
        n = c["n"]
        page = by_number[n]
        names = subjects(question, c["subject"])
        subject = names[0] if zh else next((name for name in names if name.isascii()), names[0])
        if zh and len(names) > 1:
            subject += f"（{names[2]}）"
        label = LABELS[c["property"]][0 if zh else 1]
        value = c["value"]
        if c["property"] == "family" and zh:
            value = FAMILY_ZH.get(value.casefold(), value)
        if c["property"] == "use" and zh:
            value = "白炽灯灯丝"
        edition = page["edition"]
        qualifier = c["qualifier"]
        if c["property"] == "name":
            qualifier = {
                "lead": "导语" if zh else "introduction",
                "alias": "别名" if zh else "alias",
            }.get(qualifier, qualifier)
        context = " ".join(x for x in (c["when"], qualifier) if x)
        if status == "conflict":
            context += " " + edition.get("date", "")
        if PAIR.search(question):
            lang = edition["language"]
            context += (
                (" 中文" if lang in ("zh", "zho", "chi", "cmn") else " 英文") if zh else " " + lang
            )
        context = f" ({context.strip()})" if context.strip() else ""
        amount = f"{value} {c['unit']}".strip()
        if c["property"] == "name":
            sentence = f"对应条目为 {subject}" if zh else f"The matching article is {subject}"
        elif c["property"] == "use":
            sentence = (
                f"{subject}可用于制造{amount}" if zh else f"{subject} is used in lamp filaments"
            )
        elif zh:
            sentence = f"{subject}的{label}为 {amount}"
        else:
            sentence = f"The {label} of {subject} is {amount}"
        if composition and c["property"] == "formula":
            context += (
                "（仅元素组成相符，不能据此确认同一异构体）"
                if zh
                else " (same composition only, isomer identity unverified)"
            )
        citations[sentence + context].setdefault(n, c["fragment_id"])
    lines = [
        line + " " + "".join(f"[{n}]" for n in numbers) + ("。" if zh else ".")
        for line, numbers in citations.items()
    ]
    return dict(
        status=status,
        search=state,
        claims=claims,
        missing=sorted(gap),
        independent_sources=len({c["source_id"] for c in claims}),
        lines=lines,
        scope_review=sorted(assessments),
        citation_order=[f for group in citations.values() for f in group.values()],
    )
