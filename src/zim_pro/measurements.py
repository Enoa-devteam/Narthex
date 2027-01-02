"""Keep the scale, interval and conditions of a temperature together."""

import re

NUMBER = r"[-+−]?\d+(?:\.\d+)?"
AMOUNT = rf"{NUMBER}(?:\s*(?:to|–|—|-|至)\s*{NUMBER})?"
SCALE = r"(?:°\s*[CF]|K)"
CONVERSION = rf"{AMOUNT}\s*{SCALE}"
EN_FORM = r"anhydrous|(?:mono|di|tri|tetra|penta|hexa|hepta|octa|nona|deca)?hydrate"
ZH_FORM = r"无水|無水|[一二三四五六七八九十]水合物"
FORM = rf"{EN_FORM}|{ZH_FORM}"
CONTEXT = rf"{FORM}|decomposition|decomposes|分解|(?:at\s+)?{NUMBER}\s*(?:kPa|Pa|atm|mmHg)"
READING = re.compile(
    rf"(?P<value>{AMOUNT})\s*(?P<unit>{SCALE})"
    rf"(?:\s*\(\s*{CONVERSION}(?:\s*[;,；]\s*{CONVERSION})*\s*\))?"
    rf"(?:\s*\((?P<condition>{CONTEXT})\))?"
)
TEMPERATURES = {"boiling_point", "melting_point"}


def readings(label, raw, property_name, subject, where, when):
    """Parse a whole cell or decline. Never borrow the next value's unit."""
    position = 0
    values = []
    while position < len(raw):
        match = READING.match(raw, position)
        if not match or len(values) >= 6:
            return []
        condition = match["condition"] or ""
        heading = re.search(rf"[（(]({CONTEXT})[)）]", label)
        if heading:
            condition = " / ".join(filter(None, [heading[1], condition]))
        values.append(
            dict(
                subject=subject,
                property=property_name,
                label=label,
                raw=raw,
                value=match["value"],
                unit=match["unit"].replace(" ", ""),
                qualifier=condition,
                when=when,
                locator=where,
                quote=f"{label} | {match[0]}",
            )
        )
        position = match.end()
        if position < len(raw):
            delimiter = re.compile(r"(?:\s*[;；]\s*|\s+)").match(raw, position)
            if not delimiter or delimiter.end() == len(raw):
                return []
            position = delimiter.end()
    if len(values) > 1 and not all(v["qualifier"] for v in values):
        return []
    return values


def condition_matches(question, fact):
    from .table_scope import scope_matches

    if not scope_matches(question, fact):
        return False
    qualifier = fact.get("subqualifier", fact.get("qualifier", ""))
    if fact["property"] == "elevation":
        if re.search(
            r"\belevation range\b|海拔(?:范围|範圍|区间|區間)", question, re.I
        ) and not re.search(r"–|—|to|至", fact.get("value", "")):
            return False
        peak = fact.get("peak", "")
        local = re.compile(
            r"\bat\s+(?:the\s+)?|峰顶|峰頂|山峰|[\u3400-\u9fff]峰(?!群|林|岭|嶺)"
            r"|\bof (?:Mount |(?:[\w'-]+ ){1,4}(?:Peak|Summit|Hochthron)\b)",
            re.I,
        )
        # Compare explicitly named articles independently of their translated titles.
        context = re.sub(
            r"(?:条目|條目)\s*[^，。？！]{1,64}?\s*(?:和|与|與)\s*[^，。？！]{1,64}?\s*中的",
            "",
            question,
        )
        if local.search(context):
            rest = re.sub(re.escape(fact.get("subject", "")), "", context, flags=re.I)
            if peak:
                rest = re.sub(
                    r"(?:\bat\s+(?:the\s+)?)?" + re.escape(peak) + r"(?![a-z])",
                    "",
                    rest,
                    flags=re.I,
                )
            if local.search(rest):
                return False
        qualifier = fact.get("datum", qualifier)
        datums = re.findall(
            r"\bDE-NHN\b|\b(?:NAVD|NGVD) \d{2}\b|above sea level \([A-Z]{2,6}\)"
            r"|\babove (?:NHN|NN|HN)\b|\((?:AA|NHN|NN|HN)\)",
            question,
            re.I,
        )
        return all(
            (d[1:-1] if d.startswith("(") else d).casefold() == qualifier.casefold() for d in datums
        )
    if regions := fact.get("partitions"):
        if scope := fact.get("scope"):
            question = re.sub(
                r"(?:\b(?:in|within)\s+(?:the\s+)?)?" + re.escape(scope), "", question, flags=re.I
            )
        selected = [
            r
            for r in regions
            if re.search(
                (r"(?<![a-z])" + re.escape(r) + r"(?![a-z])") if r.isascii() else re.escape(r),
                question,
                re.I,
            )
        ]
        if not selected and re.search(
            r"\b(?:in|within|section|region|sector)\b|分区|分區|局部", question, re.I
        ):
            return False
        return len(selected) <= 1 and qualifier == next(iter(selected), "")
    if fact["property"] == "density" and fact.get("unit") not in {
        "g/cm³",
        "g/cm3",
        "kg/m³",
        "kg/m3",
    }:
        return False
    if fact["property"] not in TEMPERATURES:
        return True
    if fact.get("unit") not in {"K", "°C", "°F"}:
        return False
    selected = re.findall(rf"\b(?:{EN_FORM})\b|{ZH_FORM}", question, re.I)
    pressures = re.findall(rf"(?<![\d.]){NUMBER}\s*(?:kPa|Pa|atm|mmHg)\b", question)
    if pressures and not any(
        re.search(r"(?<![\d.])" + re.escape(p) + r"\b", fact.get("qualifier", ""))
        for p in pressures
    ):
        return False
    return not selected or any(
        re.search(r"\b" + re.escape(form) + r"\b", fact.get("qualifier", ""), re.I)
        for form in selected
    )
