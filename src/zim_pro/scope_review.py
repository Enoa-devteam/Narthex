"""Classify differences between already bound geographic area observations."""

import re
from collections import defaultdict

from .equivalence import comparable
from .table_scope import ADMIN

NOTES = {
    "distinct": (
        "资料采用不同的行政范围，以下按口径分别列出。",
        "Areas are reported separately for different administrative scopes.",
    ),
    "unknown": (
        "部分条目未标明统计范围，无法确定口径是否相同。",
        "Some areas lack a scope. Comparability is uncertain.",
    ),
    "contradiction": ("同一统计范围的面积记录不一致。", "Area values disagree for the same scope."),
}


def compare_area(group):
    if not group or group[0]["property"] != "area" or len({c["when"] for c in group}) != 1:
        return None
    scopes = defaultdict(set)
    for c in group:
        label = c["qualifier"].strip().casefold()
        if label and not ADMIN.search(label):
            return None
        scopes[label].add(comparable(c)[0])
    if any(len(values) > 1 for label, values in scopes.items() if label):
        return "contradiction"
    if len(scopes) > 1:
        return "unknown" if "" in scopes else "distinct"
    return None


def all_requested(question, group):
    return all(
        c["qualifier"]
        and re.search(r"(?<![\w-])" + re.escape(c["qualifier"]) + r"(?![\w-])", question, re.I)
        for c in group
    )
