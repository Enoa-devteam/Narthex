"""Bounded, source-local field extraction. Coordinates are one-based logical HTML cells."""

import re
import unicodedata
from collections import Counter

from .entities import profile_records
from .geography import measurements
from .library.reader import clean_tree
from .measurements import TEMPERATURES, readings
from .records import entries
from .table_scope import next_header, qualify
from .variants import label_variants

LABELS = {
    "formula": r"(?:分子|化[学學])式|(?:chemical |molecular )?formula",
    "atomic_number": r"原子序[数數]|序[數数]|atomic number",
    "group": r"(?:[元族]素)?族[号號]?|group",
    "period": r"[周週]期|period",
    "symbol": r"(?:元素|化[学學])?符[号號]|(?:chemical )?symbol",
    "melting_point": r"熔[点點]|melting point",
    "boiling_point": r"沸[点點]|boiling point",
    "density": r"密度|density",
    "mass": r"原子量|atomic (?:weight|mass)",
    "date": r"日期|date",
}
TIME = re.compile(r"(?<!\d)(?:19|20)\d{2}(?:[-/.年]\d{1,2}(?:[-/.月]\d{1,2}日?)?)?")
UNIT = re.compile(r"°[CF]|kg/m[³3]|g/cm[³3]|mg|kg|g|km|mm|cm|mol|m|K|°|%|Pa|人|吨|噸|千克|克")
NUM = re.compile(r"[-+−]?\d+(?:\.\d+)?")
MAX_FIELDS = 48


def text(node):
    return " ".join(node.text(separator=" ", strip=True).replace("\u200b", "").split())


def span(node, attr):
    raw = node.attributes.get(attr) or "1"
    return min(64, max(1, int(raw))) if raw.isdecimal() and len(raw) <= 3 else 1


def grid(table, nodes=None):
    """Carry a cell through its covered rows and columns without consuming nested tables."""
    cells = {}
    for index, tr in enumerate(table.css("tr")[:512], 1):
        parent = tr.parent
        while parent and parent.tag != "table":
            parent = parent.parent
        if not parent or parent.mem_id != table.mem_id:
            continue
        col = 1
        for node in tr.iter():
            if node.tag not in ("td", "th"):
                continue
            while col in cells:
                col += 1
            if col > 64:
                break
            value = "" if node.css_first("table") else text(node)[:360]
            for j in range(col, min(65, col + span(node, "colspan"))):
                if nodes is not None:
                    nodes[j] = node
                cells[j] = (value, node.tag, index + span(node, "rowspan") - 1)
            col += span(node, "colspan")
        yield index, {k: v[:2] for k, v in sorted(cells.items())}
        cells = {k: v for k, v in cells.items() if v[2] > index}


ELEMENTS = set(
    """
H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr
Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm
Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No
Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og D T
""".split()
)


def formula_value(raw):
    # Preserve charge and hydration separators. Reject prose and detached footnotes.
    compact = re.sub(r"\s+", "", unicodedata.normalize("NFKC", raw))
    if len(compact) > 96 or not re.fullmatch(r"(?:[A-Z][a-z]?|\d|[()·])+[+−-]?", compact):
        return ""
    if not set(re.findall(r"[A-Z][a-z]?", compact)) <= ELEMENTS:
        return ""
    if compact.count("(") != compact.count(")") or not re.match("[A-Z(]", compact):
        return ""
    return compact if len(re.findall("[A-Z]", compact)) >= 2 or re.search(r"\d", compact) else ""


def atom_counts(value):
    """Compare composition only, within one article. Do not infer structural identity."""
    stack = [Counter()]
    pos = 0
    for match in re.finditer(r"([A-Z][a-z]?|[()])(\d{0,4})", value):
        token, raw = match.groups()
        count = int(raw or 1)
        if pos != match.start() or not count:
            return None
        pos = match.end()
        if token == "(":
            if raw or len(stack) >= 8:
                return None
            stack.append(Counter())
        elif token == ")":
            if len(stack) == 1 or not stack[-1]:
                return None
            for atom, n in stack.pop().items():
                stack[-1][atom] += count * n
        else:
            stack[-1][token] += count
    if pos == len(value) and len(stack) == 1 and stack[0]:
        return stack[0]
    return None


def parse_cell(label, raw, subject, where, when):
    key = next(
        (k for k, p in LABELS.items() if re.fullmatch(rf"(?:{p})(?:\s*[\(（/].*)?", label, re.I)),
        None,
    )
    if not key or not raw:
        return
    if key == "formula":
        value = formula_value(raw)
        if where.get("kind") == "cell" and raw.strip() in ELEMENTS:
            value = raw.strip()
        if not value:
            return
        return dict(
            subject=subject,
            qualifier="",
            property=key,
            value=value,
            unit="",
            when=when,
            label=label,
            raw=raw,
            quote=f"{label} | {raw}",
            locator=where,
        )
    if key == "symbol":
        m = re.match(r"""["'“]?([A-Z][a-z]?)(?![a-zA-Z])""", raw)
    elif key == "date":
        m = TIME.match(raw)
    else:
        m = NUM.match(re.sub(r"^(?:group|period|第)\s*", "", raw, flags=re.I))
    if not m:
        return
    value = m[1] if key == "symbol" else m[0]
    unit = ""
    if key not in ("date", "symbol", "group", "period", "atomic_number"):
        suffix = re.sub(r"\s+", "", raw[m.end() :])
        u = UNIT.match(suffix) or UNIT.search(label.replace("（", "(").partition("(")[2])
        unit = u[0] if u else ""
        if u and suffix.startswith(unit + "/"):
            return
    snippet = raw[: m.end()] if key == "symbol" else raw
    condition = re.search(r"[（(]([^()（）]*(?:°|at |温度|溫度)[^()（）]*)[)）]", label, re.I)
    return dict(
        subject=subject,
        qualifier=condition[1] if condition else "",
        property=key,
        value=value,
        unit=unit,
        when=when,
        label=label,
        raw=raw,
        quote=f"{label} | {snippet}",
        locator=where,
    )


def cell_facts(field, raw, name, where, when):
    for key in TEMPERATURES:
        if re.fullmatch(rf"(?:{LABELS[key]})(?:\s*[(（].*)?", field, re.I):
            return readings(field, raw, key, name, where, when)
    record = parse_cell(field, raw, name, where, when)
    if not record or record["property"] in TEMPERATURES:
        return []
    return [record]


def table_records(table, number, section, subject):
    headers = {}
    subjects_by_column = {}
    heading = None
    nodes = {}
    for row, cells in grid(table, nodes):
        heading = next_header(cells, nodes, row, heading)
        if len(cells) < 2:
            continue
        first = cells[1][0]
        if len(cells) > 2 and first.casefold() in ("name", "名称", "名稱") and cells[2][1] == "td":
            subjects_by_column = {k: v for k, (v, _) in cells.items() if k > 1}
            continue
        if all(tag == "th" for _, tag in cells.values()):
            headers = {col: val for col, (val, _) in cells.items()}
            if len(set(headers.values())) == 1:
                headers = {}
            continue
        subject_column = next(
            (
                col
                for col, label in headers.items()
                if label.casefold()
                in ("name", "element", "subject", "名称", "名稱", "元素", "项目", "項目")
            ),
            None,
        )
        if subject_column is not None:
            name = cells.get(subject_column, ("",))[0]
            if not name:
                continue
        elif len(headers) > 2:
            # A multi-entity table without a recognised subject column is not an infobox.
            continue
        else:
            name = subject
        dated = next(
            (
                v
                for c, (v, _) in cells.items()
                if headers.get(c, "").casefold() in ("date", "year", "日期", "年份", "时间", "時間")
            ),
            "",
        )
        for col, (value, tag) in cells.items():
            if col == 1 or tag == "th" or (not headers and col > 2):
                continue
            label = headers.get(col) or first
            if (
                cells[1][1] == "th"
                and len(cells) == 2
                and headers.get(1, "").casefold() not in ("name", "element", "元素")
            ):
                label = first
            if not label:
                continue
            where = dict(kind="cell", section=section, table=number, row=row, column=col)
            if (
                number == 1
                and "infobox" in (table.attributes.get("class") or "").split()
                and not subject_column
                and not subjects_by_column
                and not dated
                and len(cells) == 2
                and cells[1][1] == "th"
                and label == first
            ):
                if geo := measurements(first, value, subject, where):
                    for fact in geo:
                        fact["_heading"] = heading
                        yield fact
                    continue
            time = TIME.search(dated or label)
            parts = [s.strip() for s in re.split("[·•]", label)]
            values = [value] if len(parts) == 1 else [s.strip() for s in re.split("[·•]", value)]
            if len(parts) != len(values):
                continue
            for field, raw in zip(parts, values, strict=True):
                for record in cell_facts(field, raw, name, where, time[0] if time else ""):
                    record["original"] = value
                    if subjects_by_column and subjects_by_column.get(col) != subject:
                        record["ambiguous_subject"] = True
                    if subject_column:
                        record["locator"]["subject_column"] = subject_column
                        record["quote"] = name + " | " + record["quote"]
                    if record["when"]:
                        record["quote"] += " | " + record["when"]
                    yield record


def _mark_variants(article, results, captions):
    # A page may collect several variants under different subheadings. Preserve
    # all locators for history, but don't attribute every measurement to the page.
    boxes = {
        f["locator"]["table"]: tuple(f["locator"]["section"])
        for f in results
        if f["property"] == "formula"
        and f["locator"]["kind"] == "cell"
        and f["subject"] == article.title
        and not f.get("ambiguous_subject")
    }
    if len(boxes) > 1 and all(n in captions for n in boxes):
        labels = {n: (captions[n],) for n in boxes}
        if len(set(labels.values())) > 1:
            boxes = labels
    if len(set(boxes.values())) > 1:
        label_variants(article, results, boxes)


def extract(article, *, profiles=False):
    results = []
    headings = {}
    captions = {}
    table = paragraph = 0
    try:
        root = clean_tree(article.content)
        for node in root.css("h1,h2,h3,h4,h5,h6,table,p")[:800]:
            if node.tag == "p":
                results.extend(entries(text(node)[:1600], list(headings.values()), paragraph + 1))
            if node.tag.startswith("h"):
                level = int(node.tag[1])
                headings = {k: v for k, v in headings.items() if k < level}
                headings[level] = text(node)[:120]
                continue
            section = list(headings.values())
            if profiles:
                results.extend(
                    profile_records(node, article.title, section, table, paragraph, text)
                )
            if node.tag == "table":
                table += 1
                caption = node.css_first("caption") or node.css_first("tr")
                if caption:
                    label = text(caption)
                    if len(label) <= 90 and re.match(
                        re.escape(article.title) + r"[-–— (（][\w-]+", label, re.I
                    ):
                        captions[table] = label
                for fact in table_records(node, table, section, article.title):
                    results.append(fact)
                    if len(results) >= MAX_FIELDS:
                        break
            else:
                paragraph += 1
                content = text(node)[:1600]
                if re.match(re.escape(article.title) + r"(?![A-Za-z])", content, re.I):
                    match = re.search(
                        rf"(?i:({LABELS['formula']}))\s*(?:is |of |为|為|是|:|：)?\s*"
                        r"([A-Z(][A-Za-z₀-₉0-9()·]*(?:\s+[A-Z₀-₉0-9()][a-z]?(?![a-z])[A-Za-z₀-₉0-9()·]*)*)",
                        content[:240],
                    )
                    # Do not turn the prefix of a bond expression into a complete formula.
                    if match and re.match(r"\s*[≡≣=∼~\-–−+#/·⁻⁺]", content[match.end() :]):
                        match = None
                    if match and not re.search(
                        r"[。；;]|不是|不为|转化|生成|反应|產生|产生|\b(?:not|reacts?|converted|"
                        r"produces?|forms?|yields?|gives?|derivatives?|products?)\b",
                        content[: match.start()],
                        re.I,
                    ):
                        loc = dict(
                            kind="paragraph",
                            section=section,
                            paragraph=paragraph,
                            start=0,
                            end=match.end(),
                        )
                        fact = parse_cell(match[1], match[2], article.title, loc, "")
                        if fact and atom_counts(fact["value"]):
                            fact["quote"] = content[: match.end()]
                            results.append(fact)
                for key in ("atomic_number", "symbol", "group", "period"):
                    label = LABELS[key]
                    value = r"[A-Z][a-z]?(?![a-zA-Z])" if key == "symbol" else r"\d{1,3}(?!\d|\.\d)"
                    pattern = rf"(?i:({label}))\s*(?:is |为|為|是|:|：)?\s*({value})"
                    for m in re.finditer(pattern, content):
                        if key == "atomic_number" and m[1] in ("序数", "序數"):
                            continue
                        quote = content[max(0, m.start() - 65) : m.end() + 36]
                        results.append(
                            dict(
                                subject=article.title,
                                property=key,
                                value=m[2],
                                label=m[1],
                                raw=m[2],
                                unit="",
                                when="",
                                quote=quote,
                                locator=dict(
                                    kind="paragraph",
                                    section=section,
                                    paragraph=paragraph,
                                    start=m.start(),
                                    end=m.end(),
                                ),
                            )
                        )
                        if (
                            profiles
                            and key in ("symbol", "atomic_number")
                            and 65 < m.start() < 180
                            and content.casefold().startswith(article.title.casefold())
                            and not re.search(r"[。!?]|\.\s", content[: m.start()])
                        ):
                            # Preserve existing links and also retain a subject-inclusive span.
                            results.insert(-1, dict(results[-1], quote=content[: m.end()]))
            if len(results) >= MAX_FIELDS:
                break
    except (AttributeError, ValueError, TypeError, RuntimeError, KeyError, UnicodeError):
        return [], "article"
    # Prefer the labeled value within one source, independent of DOM order.
    qualify(results)
    _mark_variants(article, results, captions)
    compositions = [
        atom_counts(f["value"])
        for f in results
        if f["property"] == "formula"
        and not f.get("ambiguous_subject")
        and f["subject"] == article.title
        and f["locator"]["kind"] == "cell"
        and not f["when"]
    ]
    if compositions:
        results = [
            f
            for f in results
            if not (
                f["property"] == "formula"
                and f["locator"]["kind"] == "paragraph"
                and atom_counts(f["value"]) in compositions
            )
        ]
    if profiles:
        # Family names must occur verbatim in the group cell. Never derive one
        # from a group number or another article.
        for field in tuple(results):
            if field["property"] != "group" or field["locator"]["kind"] != "cell":
                continue
            raw = field["raw"]
            family = re.fullmatch(r"(?:group\s*)?\d{1,2}\s*\(([\w -]{3,40})\)", raw, re.I)
            if family and field["subject"] == article.title:
                results.append(dict(field, property="family", value=family[1].strip(), quote=raw))
    return results[:MAX_FIELDS], "located" if results else "article"


def enrich(item, article):
    records, precision = extract(article, profiles=True)
    item.update(records=records, precision=precision)
    # Never place detached values into the model input. Pair each cell with its original label.
    lines = []
    for r in records:
        if r.get("ambiguous_subject"):
            continue
        if r["subject"] == article.title and (
            r["locator"]["kind"] == "cell"
            or (
                r["property"] in ("symbol", "formula")
                and r["quote"].casefold().startswith(article.title.casefold())
            )
        ):
            line = r["quote"]
            if (
                r["property"] != "family"
                and line not in lines
                and len(line) <= (225 if r.get("variant") or r.get("scope") else 100)
            ):
                lines.append(line)
    if lines:
        item["excerpt"] = ("\n".join(lines[:8]) + "\n\n" + item["excerpt"])[:2400]
