"""Second reading of the existing shortlist. No new index or archive requests."""

import logging

from .clues import REQUEST_DESCRIPTION
from .entities import REQUEST, identity_evidence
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
        prefix = "\n".join(lines)
        if len(prefix) <= budget:
            priority = 2 if wanted and wanted <= matched else 1
            # Keep all competing readings together. No fragments of a long cell.
            enriched["excerpt"] = (prefix + "\n\n" + item["excerpt"])[:budget]
    item.update(
        records=enriched["records"], precision=enriched["precision"], excerpt=enriched["excerpt"]
    )
    return priority


def prioritize(ordered, policy, trace, budget):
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
    return sorted(ordered, key=lambda item: -item["_proof"])
