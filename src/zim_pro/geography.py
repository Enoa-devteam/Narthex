"""Measurements in a single subject's geographic infobox."""

import re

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
    rf"({NUMBER})\s*({UNIT})"
    rf"(?:\s*[(（]\s*{NUMBER}\s*({UNIT})\s*[)）])?"
    r"(?:\s*\(\s*[1-9]\d{0,2}(?:st|nd|rd|th)\s*\))?"
)


def measurement(label, raw, subject, where):
    key = next((k for k, p in LABELS.items() if re.fullmatch(p, label, re.I)), None)
    match = READING.fullmatch(raw)
    if not key or not match:
        return
    units = AREA if key == "area" else LENGTH
    unit = units.get(match[2].replace(" ", ""))
    secondary = units.get(match[3].replace(" ", "")) if match[3] else None
    if not unit or (match[3] and (not secondary or secondary == unit)):
        return
    if key != "elevation" and match[1].startswith(("-", "−")):
        return
    return dict(
        subject=subject,
        property=key,
        label=label,
        raw=raw,
        original=raw,
        value=match[1],
        unit=unit,
        qualifier="",
        when="",
        locator=where,
        quote=f"{label} | {raw}",
    )
