from zim_pro.equivalence import magnitude
from zim_pro.verification import adjudicate


def test_exact():
    assert magnitude("density", "2", "g/cm3") == magnitude("density", "2000.0", "kg/m³")
    assert magnitude("elevation", "1,500", "ft") == magnitude("elevation", "457.2", "m")
    assert magnitude("melting_point", "32", "°F") == magnitude("melting_point", "273.15", "K")
    assert magnitude("density", "1", "kg") != magnitude("density", "1000", "g")
    assert magnitude("mass", "0.99", "kg") != magnitude("mass", "1000", "g")
    assert magnitude("mass", "1,5", "g") != magnitude("mass", "15", "g")
    assert magnitude("formula", "NH4+", "") != magnitude("formula", "NH4", "")


def page(n, name, value, prop="formula", unit="", when="", qualifier=""):
    quote = f"{prop} | {value} {unit}"
    fact = dict(
        subject=name,
        property=prop,
        value=value,
        unit=unit,
        when=when,
        qualifier=qualifier,
        quote=quote,
        locator=dict(kind="cell", table=1, row=1, column=2),
    )
    return dict(
        n=n,
        title=name,
        path=name,
        edition=dict(uuid=str(n), language="zh" if n == 1 else "en"),
        records=[fact],
        body=quote,
    )


def test_d071_and_isomers():
    q = "请分别核实中英文条目 甲酚 和 Cresol 中列出的化学式，并分别引用。"
    a = page(1, "甲酚", "CH3C6H4OH")
    b = page(2, "Cresol", "C7H8O")
    result = adjudicate(q, [a, b], "searched")
    assert result["status"] == "partial"
    assert "异构体" in " ".join(result["lines"])
    assert {c["value"] for c in result["claims"]} == {"CH3C6H4OH", "C7H8O"}
    assert adjudicate(q, [a], "searched")["status"] == "partial"
    assert adjudicate(q, [a, page(2, "Cresol", "C7H6O")], "searched")["status"] == "conflict"


def test_qualifiers_and_units():
    a = page(1, "Neon", "0", "melting_point", "°C")
    for kw in ({}, {"when": "2024"}, {"qualifier": "model B"}):
        b = page(2, "Neon", "273.15", "melting_point", "K", **kw)
        r = adjudicate("Melting point of Neon?", [a, b], "searched")
        assert r["status"] == ("conflict" if kw else "supported")
        assert {c["unit"] for c in r["claims"]} == {"°C", "K"}
