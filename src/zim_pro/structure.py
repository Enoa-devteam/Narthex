"""Local planner hints. Only verbatim spans are eligible for retrieval."""

import json
import re

from .intent import EXCLUSION, RESUME

PROMPT = """
After BOOKS append one line (omit for NONE):
INTENT: {"subject":"","field":"","relation":"","clues":[],"conditions":[]}
Copy exact short spans of the latest question in the original language. Subject is the
explicit name or alias (empty if unknown), field the requested attribute, relation the
requested connection, clues up to three descriptive phrases, conditions up to three
constraints including exclusions. Use empty strings or arrays when absent. No answers.
"""


def extract(reply, question):
    lines = [
        line.partition(":")[2]
        for line in reply.splitlines()
        if line.strip().upper().startswith("INTENT:")
    ]
    if len(lines) != 1 or len(lines[0]) > 1024 or not question:
        return {}
    try:
        obj = json.loads(lines[0])
    except (ValueError, RecursionError):
        return {}
    keys = {"subject", "field", "relation", "clues", "conditions"}
    if not isinstance(obj, dict) or obj.keys() - keys:
        return {}
    positive = [EXCLUSION.split(c, 1)[0] for c in RESUME.split(question)]
    result = {}
    for key, value in obj.items():
        many = key in ("clues", "conditions")
        items = value if many else [value]
        if not isinstance(items, list) or len(items) > 3:
            return {}
        valid = []
        for span in items:
            if not isinstance(span, str):
                return {}
            if not span:
                continue
            if len(span) > 64 or not span.isprintable() or span not in question:
                return {}
            if key == "conditions" or any(span in part for part in positive):
                valid.append(span)
        if valid:
            result[key] = valid if many else valid[0]
    return result


def hints(structure):
    # Do not turn conditions, fields, or model-supplied facts into search operators.
    subject = structure.get("subject", "")
    for term in [subject, *structure.get("clues", [])]:
        if re.fullmatch(r"[\w][\w ’'-]{0,63}", term) and not term.isnumeric():
            yield term, 1.0 if term == subject else 0.6
