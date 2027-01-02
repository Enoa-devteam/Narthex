"""Second reading of the existing shortlist. No new index or archive requests."""

import logging

from .clues import REQUEST_DESCRIPTION, cues
from .entities import REQUEST, STOP, identity_evidence
from .fields import enrich
from .intent import requested_fields
from .measurements import condition_matches

log = logging.getLogger(__name__)


def inspect_page(item, question, wanted, budget):
    enriched = dict(item)
    enrich(enriched, item["article"])
    records = [
        r
        for r in enriched["records"]
        if r["subject"] == item["title"] and not r.get("ambiguous_subject")
    ]
    proof = next(
        (r for r in records if r["property"] == "name" and identity_evidence(question, r)), None
    )
    priority = 0
    if proof:
        lines = [proof["quote"]]
        matched = set()
        for r in records:
            if r["property"] not in wanted or not condition_matches(question, r):
                continue
            if r["quote"] not in lines:
                lines.append(r["quote"])
            matched.add(r["property"])
        # A second sentence can distinguish otherwise identical definitions.
        # Retain only a verified extension of this exact lead and keep fields in budget.
        for record in records:
            if (
                proof["qualifier"] == "lead"
                and record["property"] == "name"
                and record["qualifier"] == "lead"
                and record["locator"].get("paragraph") == proof["locator"].get("paragraph")
                and record["quote"].startswith(lines[0])
                and record["quote"] != lines[0]
                and len(record["quote"]) <= 320
                and identity_evidence(question, record)
                and len("\n".join([record["quote"], *lines[1:]])) <= budget
            ):
                lines[0] = record["quote"]
                break
        prefix = "\n".join(lines)
        if len(prefix) <= budget:
            priority = 2 if wanted and wanted <= matched else 1
            # Keep all competing readings together. No fragments of a long cell.
            enriched["excerpt"] = (prefix + "\n\n" + item["excerpt"])[:budget]
    item.update(
        records=enriched["records"], precision=enriched["precision"], excerpt=enriched["excerpt"]
    )
    return priority


GENERIC = set(
    "located situated place city district mountain valley region lake river park province "
    "between separating connecting range north south east west county village island "
    "national state border glacial small country glacier ocean upper lower part".split()
)


def reserve(item, terms, wanted, budget):
    # This is a passage-selection hint only. The verifier receives unmodified records.
    records = [
        r
        for r in item.get("records", [])
        if r["subject"] == item["title"] and not r.get("ambiguous_subject")
    ]
    cells = list(
        dict.fromkeys(
            r["quote"]
            for r in records
            if r["property"] in wanted and r.get("locator", {}).get("kind") == "cell"
        )
    )
    if not cells:
        return
    best = None
    for fact in records:
        if fact.get("qualifier") != "lead" or fact["property"] != "name":
            continue
        lead = fact["quote"]
        overlap = terms & cues(lead)
        prefix = "\n".join([lead, *cells])
        if len(overlap) >= 2 and len(prefix) <= budget and (not best or len(overlap) > best[0]):
            best = (len(overlap), prefix)
    return best


def prioritize(ordered, policy, trace, budget, queries=()):
    q = policy.question
    if (
        policy.requested
        or policy.ambiguous
        or not (REQUEST_DESCRIPTION.search(q) or REQUEST.search(q))
    ):
        return ordered
    wanted = set(requested_fields(q)) - {"name"}
    for item in ordered:
        try:
            score = inspect_page(item, q, wanted, budget)
        except Exception:
            log.warning("Cannot re-read %s", item["path"], exc_info=True)
            score = 0
        item["_proof"] = score
        if trace:
            trace.mark(
                item["_candidate"], reread=("unmatched", "identity", "identity_and_fields")[score]
            )
    ranked = sorted(ordered, key=lambda item: -item["_proof"])
    if not wanted or not REQUEST_DESCRIPTION.search(q):
        return ranked
    terms = {
        t
        for t in cues(q + " " + " ".join(queries[:5])) - STOP - GENERIC
        if len(t) >= 4 and not t.isnumeric()
    }
    if len(terms) < 2:
        return ranked
    candidates = []
    for index, item in enumerate(ranked):
        if item["_proof"]:
            continue
        if match := reserve(item, terms, wanted, budget):
            candidates.append((match[0], index, match[1]))
    if candidates:
        _, index, prefix = max(candidates, key=lambda c: c[0])
        for count, i, _ in candidates:
            if trace:
                trace.mark(
                    ranked[i]["_candidate"],
                    deferred="reserved" if i == index else "reserve_limit",
                    clue_count=count,
                )
        item = ranked.pop(index)
        item["_reserved"] = True
        item["excerpt"] = (prefix + "\n\n" + item["excerpt"])[:budget]
        ranked.insert(sum(bool(it["_proof"]) for it in ranked), item)
    return ranked
