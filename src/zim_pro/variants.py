"""Constrain same-page measurements to one explicitly selected section."""

import re
from collections import Counter

ORDINALS = (
    ("first", "1st", "第一代", "第1代"),
    ("second", "2nd", "第二代", "第2代"),
    ("third", "3rd", "第三代", "第3代"),
    ("fourth", "4th", "第四代", "第4代"),
)


def generations(text):
    return {
        names[0]
        for names in ORDINALS
        if any(x in text for x in names[2:])
        or re.search(rf"\b(?:{names[0]}|{names[1]})[- ]generation\b", text, re.I)
    }


def label_variants(article, results, boxes):
    counts = Counter(s[-1] for s in boxes.values() if s)
    for f in results:
        section = boxes.get(f["locator"].get("table"))
        if (
            not section
            or section[-1].casefold() == article.title.casefold()
            or f.get("ambiguous_subject")
        ):
            continue
        label = section[-1]
        if not label.strip() or re.search(r"[\[\]<>\n|]", label):
            f["ambiguous_subject"] = True
            continue
        # Selecting a heading must never turn an unparsed range into a scalar.
        if f["property"] in {"melting_point", "boiling_point"} and (
            f["unit"] not in {"°C", "°F", "K"}
            or ("decomposition" in f["raw"].casefold() and "decomposition" not in f["qualifier"])
        ):
            f["ambiguous_subject"] = True
            continue
        f["variant"] = label
        f["shared_heading"] = counts[label] > 1
        f["qualifier"] = " / ".join(filter(None, [label, f["qualifier"]]))
        f["quote"] = label + " | " + f["quote"]


def selection(question, records):
    variants = {r["variant"] for r in records if r.get("variant")}
    if not variants:
        return None
    requested = generations(question)
    hits = {
        v
        for v in variants
        if re.search(r"(?<![a-z0-9])" + re.escape(v) + r"(?![a-z0-9])", question, re.I)
        or (requested and generations(v) == requested)
    }
    if (
        len(hits) != 1
        or len(requested) > 1
        or re.search(r"\b(?:not|except)\b|不是|排除", question, re.I)
    ):
        return ""
    chosen = next(iter(hits))
    if any(r.get("shared_heading") and r.get("variant") == chosen for r in records):
        return ""
    return chosen


def clarification(question, pages, wanted, zh):
    for p in pages:
        if not p["title"] or p["title"].casefold() not in question.casefold():
            continue
        if selection(question, p["records"]) != "":
            continue
        names = sorted(
            {
                r["variant"]
                for r in p["records"]
                if r.get("variant") and r["property"] in wanted and r["quote"] in p["body"]
            }
        )
        if names:
            prefix = (
                "请指明所需的代次或变体，例如 "
                if zh
                else "Please specify a generation or variant, for example "
            )
            return [prefix + " / ".join(names[:4]) + ("。" if zh else ".")]
    return []
