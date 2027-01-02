"""Measurements in a single subject's geographic infobox."""

import re
from fractions import Fraction

LABELS = {
    "elevation": r"海拔|Elevation",
    "mean_depth": r"平均深度|Average depth|Mean depth",
    "max_depth": r"最大深度|Max\. depth|Maximum depth",
    "area": r"表?面[积積]|(?:Surface )?area",
}
NUMBER = r"[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
LENGTH = {
    "公尺": "m",
    "米": "m",
    "m": "m",
    "英尺": "ft",
    "ft": "ft",
    "feet": "ft",
    "foot": "ft",
    "km": "km",
    "公里": "km",
}
AREA = {
    "km²": "km²",
    "km2": "km²",
    "平方公里": "km²",
    "平方千米": "km²",
    "m²": "m²",
    "m2": "m²",
    "平方米": "m²",
    "sqmi": "sq mi",
    "mi2": "sq mi",
    "mi²": "sq mi",
    "平方英里": "sq mi",
}
UNIT = r"(?:(?:km|mi|m)\s*[²2]|sq mi|[A-Za-z一-龥]+)"
READING = re.compile(
    rf"(?P<value>{NUMBER})(?:\s*(?:–|—|to|至)\s*(?P<end>{NUMBER}))?\s*(?P<unit>{UNIT})"
    r"(?:\s+(?P<level>above sea level \([A-Z]{2,6}\)|above (?:NHN|NN|HN)|\((?:AA|NHN|NN|HN)\)))?"
    rf"(?:(?:\s*[(（]\s*(?P<other>{NUMBER})\s*(?P<scale>{UNIT})"
    r"(?:\s+(?P<inches>\d{1,2})\s+in)?\s*[)）])"
    rf"|\s+(?P<parallel>{NUMBER})\s*(?P<parallel_scale>{UNIT}))?"
    r"(?:\s+(?P<datum>DE-NHN|(?:NAVD|NGVD) \d{2}))?"
    r"(?:\s*\(\s*[1-9]\d{0,2}(?:st|nd|rd|th)\s*\)"
    r"|\s*（第[1-9]\d{0,3}）|\s+(?:Ranked [1-9]\d{0,3}(?:st|nd|rd|th)|第[1-9]\d{0,3}))?"
)
FACTORS = {
    "m": 1,
    "ft": Fraction("0.3048"),
    "km": 1000,
    "m²": 1,
    "km²": 1000000,
    "sq mi": Fraction("1609.344") ** 2,
}
REGION = re.compile(r"(?:,\s*|\s+)([A-Z][a-zA-Z -]{1,48}|[一-龥]{2,16})[:：]\s*")


def amount(s):
    return Fraction(s.replace(",", "").replace("−", "-"))


def parse(key, part):
    m = READING.fullmatch(part)
    if not m:
        return
    units = AREA if key == "area" else LENGTH
    unit = units.get(m["unit"].replace(" ", ""))
    value = m["value"]
    start = amount(value)
    if not unit or (key != "elevation" and start < 0):
        return
    other = m["other"] or m["parallel"]
    datum = m["level"] or m["datum"]
    if datum and (key != "elevation" or (m["level"] and m["datum"])):
        return
    if m["end"]:
        if other or amount(m["end"]) <= start:
            return
        value = part[: m.end("end")]
    if other:
        scale = units.get((m["scale"] or m["parallel_scale"]).replace(" ", ""))
        if not scale or scale == unit:
            return
        # The secondary value is used only to check the original reading.
        expected = start * FACTORS[unit] / FACTORS[scale]
        converted = amount(other)
        tolerance = max(Fraction(1, 2 * 10 ** len(other.partition(".")[2])), abs(expected) / 200)
        if m["inches"]:
            if scale != "ft" or not other.isdecimal() or int(m["inches"]) >= 12:
                return
            converted += Fraction(int(m["inches"]), 12)
            tolerance = Fraction(1, 24)
        elif "." not in other and other.endswith("0"):
            # Permit rounding to two significant digits only when trailing zeros support it.
            digits = str(abs(int(converted)))
            places = min(len(digits) - len(digits.rstrip("0")), max(0, len(digits) - 2))
            tolerance = max(tolerance, min(Fraction(10**places, 2), abs(expected) / 20))
        if abs(expected - converted) > tolerance:
            return
    if datum and datum.startswith("("):
        datum = datum[1:-1]
    return value, unit, datum


# Only labelled topographic names, never arbitrary parenthetical comments.
SUMMIT = re.compile(
    r"\s+[(（](?P<name>(?:(?:Mount|Peak|Summit|Mt\.) [A-Z][\w'-]*(?: [A-Z][\w'-]*){0,4}"
    r"|(?:[A-Z][\w'-]* ){1,4}(?:Peak|Summit|Top|Hochthron|Horn|Mountain)"
    r"|[一-龥]{1,18}[峰頂顶]))[)）]$"
)
INTERVAL = re.compile(r"\s*(?:–|—|至|\bto\b)\s*")


def reading(key, fragment):
    peak = ""
    if key == "elevation" and (location := SUMMIT.search(fragment)):
        peak = location["name"]
        fragment = fragment[: location.start()]
    if result := parse(key, fragment):
        return (*result, peak)
    sides = INTERVAL.split(fragment)
    if len(sides) != 2:
        return
    first, last = (parse(key, x) for x in sides)
    if not first or not last or first[1:] != last[1:]:
        return
    if not all(re.fullmatch(NUMBER, x[0]) for x in (first, last)):
        return
    if amount(first[0]) >= amount(last[0]):
        return
    return f"{first[0]}–{last[0]}", first[1], first[2], peak


def measurements(label, raw, subject, where):
    key = next((k for k, p in LABELS.items() if re.fullmatch(p, label, re.I)), None)
    if not key or len(raw) >= 360:
        return []
    parts = REGION.split(raw)
    names = parts[1::2]
    if names and (
        key != "area"
        or len(names) < 2
        or len(names) > 4
        or len(set(s.casefold() for s in names)) != len(names)
    ):
        return []
    records = []
    for name, fragment in zip(["", *names], parts[::2], strict=True):
        result = reading(key, fragment)
        if not result:
            return []
        value, unit, datum, peak = result
        start = raw.find(name + ":") if name else 0
        if start < 0:
            start = raw.find(name + "：")
        snippet = raw[start : raw.index(fragment, start) + len(fragment)]
        records.append(
            dict(
                subject=subject,
                property=key,
                label=label,
                raw=raw,
                original=raw,
                value=value,
                unit=unit,
                qualifier=" / ".join(filter(None, (name, peak, datum))),
                peak=peak,
                datum=datum or "",
                when="",
                locator=where,
                partitions=names,
                quote=f"{label} | {snippet}",
            )
        )
    return records
