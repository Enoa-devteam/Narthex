"""Source-local numeric statements, separate from scientific infoboxes."""

import re
from decimal import Decimal

ENTRY = re.compile(
    r"(?:^|[。；])\s*(?:(?P<date>(?:19|20)\d\d(?:年\d{1,2}月\d{1,2}日|年|-\d\d-\d\d)?)\s*[,，]?\s*)?"
    r"(?P<subject>[\w-]{2,36}?)的(?P<metric>登记值|记录值|读数|数量|总量|库存|产量|金额)"
    r"(?:[（(](?P<basis>[^()（）。，\n]{1,24})[）)])?\s*(?:为|是|[:：])\s*"
    r"(?P<amount>[+-]?\d{1,15}(?:\.\d{1,8})?)\s*(?P<unit>[a-zA-Z%°³/千克吨件个台元米人箱枚]{0,8})(?=[。；]|$)"
)
QUERY = re.compile(
    r"(?:关于|對|对(?!照)|核对|比较|查询)([\w-]{2,36}?)的(?:记录|登记值|记录值|读数|数量|总量|库存|产量|金额)"
)
COMPARE = re.compile(r"对照|核对|比较|一致|分别|分歧|相同|冲突")


def search_subject(question):
    match = QUERY.search(question)
    return match[1] if match else ""


def entries(content, section, index):
    for m in ENTRY.finditer(content):
        d = m.groupdict("")
        if re.search(r"并非|不确定|约|可能|不是", m[0]):
            continue
        yield dict(
            subject=d["subject"],
            property="record",
            value=d["amount"],
            unit=d["unit"],
            when=d["date"],
            qualifier=" ".join((d["metric"], d["basis"])).strip(),
            quote=m[0].lstrip("。； "),
            label=d["metric"],
            raw=m[0],
            locator=dict(
                kind="paragraph", section=section, paragraph=index, start=m.start(), end=m.end()
            ),
        )


def compare(question, pages, state, check):
    if state not in ("searched", "incomplete"):
        return
    subject = search_subject(question)
    pair = bool(COMPARE.search(question))
    if not subject and "台账" not in question and not pair:
        return
    claims = {}
    lines = []
    issuers = set()
    for page in pages:
        for fact in page["records"]:
            if fact["property"] != "record":
                continue
            if subject and fact["subject"] != subject or fact["subject"] not in question:
                continue
            if fact["label"] not in question and "记录" not in question and "台账" not in question:
                continue
            if re.search(r"[\[\]<>\n]", page["title"]):
                continue
            c = check(dict(fact, n=page["n"]), pages)
            if not c:
                continue
            key = tuple(
                c[k] for k in ("source_id", "subject", "value", "unit", "when", "qualifier")
            )
            if key in claims:
                continue
            claims[key] = c
            if issuer := re.search(r"台账([甲乙丙丁])", page["title"]):
                issuers.add(issuer[1])
            lines.append(
                f"{page['title']} · {c['when']} {c['subject']}的{c['qualifier']}为 "
                f"{c['value']}{c['unit']} [{c['n']}]。"
            )
    if not claims and not (subject or "台账" in question):
        return
    rows = list(claims.values())
    count = len({c["source_id"] for c in rows})
    contexts = {(c["subject"], c["when"], c["unit"], c["qualifier"]) for c in rows}
    missing = pair and (count < 2 or ("甲乙" in question and not {"甲", "乙"} <= issuers))
    if state == "incomplete":
        status = state
    elif not rows:
        status = "insufficient"
    elif missing:
        status = "partial"
        lines.append("缺少可独立核查的另一方记录，无法判断是否一致。")
    elif len(contexts) > 1:
        status = "partial"
        lines.append("记录主体、时间、单位或口径不同，无法直接比较。")
    elif len({Decimal(c["value"]) for c in rows}) > 1:
        status = "conflict"
        lines.append("各项记录不一致，现有证据无法判定哪项正确。")
    else:
        status = "supported"
        if pair:
            lines.append("所查记录的数值一致。")
    return dict(
        status=status,
        claims=rows,
        lines=lines,
        independent_sources=count,
        citation_order=[c["fragment_id"] for c in rows],
    )
