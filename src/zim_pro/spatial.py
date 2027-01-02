"""Verify a local reader's proposed links against one definition. Return offsets only."""

import re

REQUEST = re.compile(
    r"\b(?:between|separat(?:ing|es)|connect(?:ing|s)|(?:north|south|east|west) of)\b"
    r"|之间|之間|分隔|连接|連接|以[东西東南北]",
    re.I,
)
PROMPT = """
Also include a links array for the requested spatial relationships in this quotation.
Each link has exactly these keys:
{"subject":"article title","relation":"between","objects":["place A","place B"],
"direction":"","qualifiers":["short literal constraint"]}
Use exact continuous text from the quoted evidence for every span. Use the actual
connecting verb (between, separating, separates, connecting, connects) and its two
objects in source order. For 'north of X' use relation 'of', direction 'north',
objects ["X"]. Include other constraints like the region in qualifiers, or [].
Use the same subject if the immediately following sentence starts with It.
Return one to three links in the same JSON object as id and quote. No reasoning.
"""


def spans(link, title, quote):
    if not isinstance(link, dict) or set(link) != {
        "subject",
        "relation",
        "objects",
        "direction",
        "qualifiers",
    }:
        return
    subject, verb, direction = link["subject"], link["relation"], link["direction"]
    objects, conditions = link["objects"], link["qualifiers"]
    if subject != title or not isinstance(verb, str) or not isinstance(direction, str):
        return
    if not isinstance(objects, list) or not isinstance(conditions, list) or len(conditions) > 3:
        return
    if not all(
        isinstance(x, str) and 1 <= len(x) <= 80 and x.strip() == x and x in quote
        for x in objects + conditions
    ):
        return
    if any(not re.fullmatch(r"[\w’'-]+(?: [\w’'-]+){0,8}", x) for x in objects):
        return
    if direction:
        if direction not in ("north", "south", "east", "west") or verb != "of" or len(objects) != 1:
            return
        pattern = (
            rf"(?P<direction>{direction}) (?P<relation>of) "
            rf"(?:the )?(?P<first>{re.escape(objects[0])})"
        )
    else:
        if (
            verb not in ("between", "separating", "separates", "connecting", "connects")
            or len(objects) != 2
            or objects[0] == objects[1]
        ):
            return
        joiner = {"between": "and", "separating": "from", "separates": "from"}.get(
            verb, "(?:and|to|with)"
        )
        pattern = (
            rf"(?P<relation>{verb}) (?:the )?(?P<first>{re.escape(objects[0])}) "
            rf"{joiner} (?:the )?(?P<second>{re.escape(objects[1])})"
        )
    start = re.match(r"(?:The )?(?P<subject>" + re.escape(title) + r")(?!\w)", quote)
    match = re.search(r"\b" + pattern + r"(?![\w-])", quote)
    if not start or not match or start.end() >= match.start():
        return
    prefix = quote[start.end() : match.start()]
    prefix = re.sub(r"\([^()]{1,140}\)", " ", prefix)
    # Allow only the immediately following "It connects/separates ...".
    if verb in ("connects", "separates") and prefix.endswith(". It "):
        prefix = prefix[:-5]
    if re.search(
        r"[;.!?]|\b(?:not|never|but|while|whereas|which|where|near|beside)\b", prefix, re.I
    ):
        return
    if not re.match(r"\s+(?:is|are|lies|stands|sits|runs)\b", prefix):
        return
    if len(re.findall(r"\b(?:is|are|lies|stands|sits|runs)\b", prefix, re.I)) != 1:
        return
    end = re.search(r"[;.!?]", re.sub(r"\([^()]{1,140}\)", lambda m: " " * len(m[0]), quote))
    clause = quote[: end.start()] if end else quote
    if any(c not in clause for c in conditions):
        return
    return dict(
        subject=start.span("subject"),
        relation=match.span("relation"),
        objects=[match.span("first")] + ([] if direction else [match.span("second")]),
        direction=match.span("direction") if direction else None,
        qualifiers=[(clause.index(c), clause.index(c) + len(c)) for c in conditions],
    )


def verify(links, title, proof, evidence, question=""):
    if (
        not isinstance(links, list)
        or not 1 <= len(links) <= 3
        or not proof
        or proof not in evidence
    ):
        return
    result = [spans(link, title, proof) for link in links]
    if all(result) and len({r["relation"] for r in result}) == len(result):
        # A correct subset cannot justify promoting a compound relation.
        for trigger, verbs in (
            (r"\bbetween\b|之[间間]", {"between"}),
            (r"\bconnect(?:ing|s)\b|[连連]接", {"connecting", "connects"}),
            (r"\bseparat(?:ing|es)\b|分隔", {"separating", "separates"}),
        ):
            if re.search(trigger, question, re.I) and not any(
                x["relation"] in verbs for x in links
            ):
                return
        for point in ("north", "south", "east", "west"):
            if re.search(rf"\b{point} of\b", question, re.I) and not any(
                x["direction"] == point for x in links
            ):
                return
        return dict(start=evidence.index(proof), links=result)
