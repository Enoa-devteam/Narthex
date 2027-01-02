"""Scope repeated infobox measurements using their full-width parent headers."""

import re

ADMIN = re.compile(
    r"\b(?:county|borough|province|district|region|municipality|territory|sector|zone)\b|行政区|行政區|辖区|轄區|分区|分區",
    re.I,
)


def next_header(cells, nodes, row, previous):
    if len(cells) != 2:
        return None
    node = nodes[1]
    if node.mem_id != nodes[2].mem_id:
        if all(tag == "th" for _, tag in cells.values()):
            return None
        return previous
    classes = (node.attributes.get("class") or "").split()
    label = cells[1][0]
    if (node.tag == "th" or "infobox-subheader" in classes) and (
        1 < len(label) <= 64 and re.fullmatch(r"[\w .()’'–-]+", label)
    ):
        return label, row
    return None


def qualify(records):
    groups = {}
    for fact in records:
        if scope := fact.get("_heading"):
            key = (fact["locator"]["table"], fact["property"])
            groups.setdefault(key, set()).add(scope[0])
    for fact in records:
        if not (scope := fact.pop("_heading", None)):
            continue
        label, row = scope
        options = groups[fact["locator"]["table"], fact["property"]]
        if len(options) < 2 and not ADMIN.search(label):
            continue
        fact["scopes"] = sorted(options)
        fact["scope"] = label
        fact["subqualifier"] = fact["qualifier"]
        fact["qualifier"] = " / ".join(filter(None, [label, fact["qualifier"]]))
        fact["locator"] = dict(fact["locator"], scope_row=row)
        fact["quote"] = f"{label} | {fact['quote']}"


def scope_matches(question, fact):
    if not (options := fact.get("scopes")):
        return True
    selected = []
    for label in sorted(options, key=len, reverse=True):
        if any(label.casefold() in s.casefold() for s in selected):
            continue
        pattern = re.escape(label)
        if label.isascii():
            pattern = rf"(?<![a-z-]){pattern}(?![a-z-])"
        if re.search(pattern, question, re.I):
            selected.append(label)
    if selected:
        return fact["scope"] in selected
    # Unqualified requests expose the different parent groups, including conflicts.
    return not ADMIN.search(re.sub(re.escape(fact["subject"]), "", question, flags=re.I))
