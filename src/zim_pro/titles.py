"""An optional exact title channel. Keep full-text RRF scores and read budgets intact."""

import re
import time
from collections import Counter

from .library.reader import resolve_redirects

MAX_TITLES = 12
MAX_RESERVED = 8
PER_ARCHIVE = 2


def literal_subjects(question):
    """Use the user's intact field argument before any planner vocabulary."""
    names = []
    pair = re.search(
        r"(?:条目|條目)\s*([^，。？！]{1,64}?)\s*(?:和|与|與)\s*([^，。？！]{1,64}?)\s*(?:中|的)",
        question,
    )
    if pair:
        names.extend(pair.groups())
    match = re.search(
        r"\b(?:formula|melting point|boiling point|atomic number|symbol|elevation|area|depth)"
        r"(?: is listed)? (?:for|of) (?:anhydrous )?([\w][\w,\-–'’() ]{0,63})(?=[?.!]|$)",
        question,
        re.I,
    )
    if match:
        names.append(match[1].strip())
    if re.search(r"[\u3400-\u9fff]", question):
        names.extend(
            re.findall(
                r"(?<![\w-])([A-Za-z0-9][\w,\-–'’() ]{1,63}?)\s*的(?:分子式|化学式|熔点)", question
            )
        )
    return list(dict.fromkeys(names))[:3]


def probes(question, searches):
    """Quoted names, short subjects, standalone aliases, then repeated planner terms."""
    names = re.findall(r'[“「《"]([^”」》"\n]{1,64})[”」》"]', question)
    names += literal_subjects(question)
    names += re.findall(r"^(?:请问|請問)?([\u3400-\u9fff]{1,8})的", question)
    # An embedded foreign title may appear only once in the planner's phrases.
    if re.search(r"[\u3400-\u9fff]", question):
        names.extend(
            re.findall(r"(?<![a-zA-Z])[A-Za-z][A-Za-z-]{2,}(?: [a-zA-Z-]+){0,4}", question)
        )
    if re.fullmatch(r"[\w -]{1,45}", question):
        names.append(question)
    queries = [q for q, weight in searches if weight >= 1]
    names += [q for q in queries if " " not in q]
    counts = Counter(w for q in queries for w in q.split())
    names += [w for w, n in counts.most_common(5) if n > 1]
    names += queries
    return list(dict.fromkeys(n.strip() for n in names if n.strip() and len(n) <= 64))[:MAX_TITLES]


def add_titles(archive, row, names, candidates, trace=None, cancel=None, deadline=None):
    hits = 0
    for priority, name in enumerate(names[:MAX_TITLES]):
        if (cancel and cancel.is_set()) or (deadline is not None and time.monotonic() >= deadline):
            break
        try:
            entry = next(
                (
                    archive.get_entry_by_title(t)
                    for t in dict.fromkeys([name, name[:1].upper() + name[1:]])
                    if archive.has_entry_by_title(t)
                ),
                None,
            )
            target = resolve_redirects(entry) if entry is not None else None
        except (KeyError, RuntimeError, OSError):
            if trace:
                trace.search(row["id"], name, name, 0, "failed", 0)
            continue
        if trace:
            trace.search(row["id"], name, name, 0, "exact_title", int(target is not None))
        if target is None:
            continue
        key = row["id"], target.path
        candidate = candidates.setdefault(
            key, dict(row=row, title=target.title, path=target.path, score=0.0, found_by=set())
        )
        if entry.path != target.path:
            # If full text returned the redirect, fold its votes into the canonical page.
            redirect = candidates.pop((row["id"], entry.path), None)
            if redirect:
                candidate["score"] = max(candidate["score"], redirect["score"])
                candidate["found_by"].update(redirect["found_by"])
        candidate.setdefault("title_priority", priority)
        candidate.setdefault("exact", []).append(name)
        candidate["found_by"].add(name)
        hits += 1
    return hits


def reading_order(candidates, trace):
    ordered = sorted(candidates, key=lambda c: -c["score"])
    reserved, others = [], []
    used = Counter()
    ranked = sorted(
        enumerate(ordered, 1), key=lambda pair: pair[1].get("title_priority", MAX_TITLES)
    )
    for pos, c in ranked:
        book = c["row"]["id"]
        exact = c.get("exact", [])
        reserve = bool(exact and used[book] < PER_ARCHIVE and len(reserved) < MAX_RESERVED)
        if reserve:
            used[book] += 1
            reserved.append(c)
        else:
            others.append(c)
        if trace:
            trace.mark(
                c, weighted_rank=pos, weighted_score=c["score"], exact=exact, reserved=reserve
            )
    return reserved + sorted(others, key=lambda c: -c["score"])


def disambiguation(title, text):
    return bool(
        re.search(
            r"消[歧岐]义|消[歧岐]義|\(disambiguation\)|may (?:also )?refer to[ :：]|可以?指[：:]",
            title + "\n" + text[:380],
            re.I,
        )
    )
