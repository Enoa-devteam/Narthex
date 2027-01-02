"""Comparison keys for already bound claims. Never change a citation or identify an entity."""

import re
from fractions import Fraction

from .fields import atom_counts, formula_value

LENGTH = {"m": 1, "ft": Fraction("0.3048"), "km": 1000, "cm": Fraction(1, 100)}
SCALES = {
    "density": {"kg/m³": 1, "kg/m3": 1, "g/cm³": 1000, "g/cm3": 1000},
    "mass": {"g": 1, "克": 1, "kg": 1000, "千克": 1000, "mg": Fraction(1, 1000)},
    "elevation": LENGTH,
    "max_depth": LENGTH,
    "mean_depth": LENGTH,
    "area": {"m²": 1, "km²": 1_000_000},
}
NUM = re.compile(r"[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def magnitude(prop, value, unit):
    if prop == "formula" and not unit and formula_value(value) == value:
        if counts := atom_counts(value):
            return "composition", tuple(sorted(counts.items()))
    if len(value) <= 64 and NUM.fullmatch(value):
        n = Fraction(value.replace("−", "-").replace(",", ""))
        if prop in ("melting_point", "boiling_point"):
            if unit == "°F":
                return "kelvin", (n - 32) * 5 / 9 + Fraction("273.15")
            if unit in ("K", "°C"):
                return "kelvin", n + (Fraction("273.15") if unit == "°C" else 0)
        if unit in SCALES.get(prop, {}):
            return "scaled", n * SCALES[prop][unit]
    return "literal", value, unit


def comparable(claim):
    return (
        magnitude(claim["property"], claim["value"], claim["unit"]),
        claim["when"],
        claim["qualifier"],
    )


def composition_only(group):
    """A composition match across spellings says nothing about isomer or connectivity."""
    return (
        len({c["value"] for c in group}) > 1
        and all(c["property"] == "formula" for c in group)
        and len({comparable(c) for c in group}) == 1
    )
