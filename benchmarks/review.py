"""Aggregate the frozen v0.1 replay without exporting questions, model text or passages."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from zim_pro.eval_report import fields_missing

from .bank import COUNTS, load, protocol_for, replay_conflicts


def trial_flags(case, row, archives):
    """Mechanical gates only. Correct meaning, extra facts and attribution still need review."""
    flags = set()
    if row.get("failure"):
        flags.add("request_failed")
    expected = {(archives[k]["book"], p) for k, p in case["sources"]}
    allowed = {archives[k]["book"] for k in case["scope"]}
    sent = {s["n"]: (s["book"], s["path"]) for s in row.get("trace", {}).get("sources", [])}
    cited = [int(x) for x in re.findall(r"\[(\d+)\]", row.get("answer", ""))]
    refs = {s["n"]: (s["book"], s["path"]) for s in row.get("sources", [])}
    if any(book not in allowed for book, _ in [*sent.values(), *row.get("read", [])]):
        flags.add("outside_scope")
    if expected - set(map(tuple, row.get("read", []))):
        flags.add("target_not_read")
    if expected - {sent.get(n) for n in cited}:
        flags.add("missing_source")
    if not all(n in sent and sent[n] == refs.get(n) for n in cited):
        flags.add("source_mismatch")
    checks = row.get("citation_checks", [])
    if Counter(cited) != Counter(c["n"] for c in checks if c["valid"]):
        flags.add("broken_link")
    if fields_missing(row.get("answer", ""), case["fields"]):
        flags.add("missing_value")
    for key, unit in case.get("units", {}).items():
        if not re.search(
            r"(?<![\d.,])"
            + re.escape(case["fields"][key])
            + r"\s*"
            + re.escape(unit)
            + r"(?![\w²³/])",
            row.get("answer", ""),
        ):
            flags.add("missing_unit")
    verdict = row.get("verification", {})
    status = verdict.get("status", "unknown")
    category = case["category"]
    if category == "absent":
        if status not in {"no_hits", "insufficient"} or cited or verdict.get("claims"):
            flags.add("not_refused")
    elif category == "conflict":
        if status != "conflict":
            flags.add("undisclosed_conflict")
    elif status != "supported":
        flags.add("not_fully_supported")
    for claim in verdict.get("claims", []):
        if not any(
            c["valid"] and c["n"] == claim["n"] and c["fragment"] == claim["fragment_id"]
            for c in checks
        ):
            flags.add("unbound_claim")
    return flags


def vector_flags(case, row, protocol):
    if "encoder" not in protocol or case["category"] == "conflict":
        return set()
    data = row.get("trace", {}).get("vectors", {})
    expected = {protocol["archives"][s]["book"] for s in case["scope"]}
    active = {b["book"] for b in data.get("books", []) if b.get("state") == "ok" and b.get("hits")}
    if version := protocol["encoder"].get("version"):
        if (
            data.get("version") != version
            or data.get("fallback")
            or data.get("policy", "always") != protocol["retrieval"]
        ):
            return {"vector_scope_or_fallback"}
    if data.get("encoder") != protocol["encoder"]["onnx_sha256"] or active != expected:
        return {"vector_scope_or_fallback"}
    return set()


def aggregate(report):
    conditions = report["conditions"]
    suite = conditions["suite"]
    if suite not in (
        "acceptance",
        "acceptance45",
        "acceptance46",
        "acceptance47",
        "acceptance48",
        "acceptance49",
        "acceptance410",
        "acceptance411",
        "acceptance412",
    ):
        raise ValueError("Require a matching real acceptance replay with --passages")
    cases = load(suite)
    protocol = dict(protocol_for(suite), synthetic_cases=replay_conflicts(suite, cases))
    fingerprint = hashlib.sha256(json.dumps([protocol, cases], sort_keys=True).encode()).hexdigest()
    if (
        conditions["mode"] != "real"
        or not conditions.get("passages")
        or conditions["corpus"] != fingerprint
        or conditions["snapshots"] != protocol["archives"]
    ):
        raise ValueError("Require a matching real acceptance replay with --passages")
    grouped = defaultdict(list)
    chats = set()
    for r in report["trials"]:
        if suite != "acceptance" and not r.get("chat"):
            raise ValueError("Missing independent session")
        if chat := r.get("chat"):
            if chat in chats:
                raise ValueError("Conversation was reused")
            chats.add(chat)
        grouped[r["id"]].append(r)
    if set(grouped) != {c["id"] for c in cases}:
        raise ValueError("Wrong case set")
    counts = Counter()
    details = {}
    for case in cases:
        rows = grouped[case["id"]]
        if [r["phase"] for r in rows] != ["app_cold", "warm", "warm"]:
            raise ValueError("Expected one initial and two warm requests")
        if any(r["category"] != case["category"] or r["mode"] != "real" for r in rows):
            raise ValueError("Wrong category or mode")
        flags = [
            trial_flags(case, row, protocol["archives"]) | vector_flags(case, row, protocol)
            for row in rows
        ]
        if not any(flags):
            counts[case["category"]] += 1
        details[case["id"]] = {
            "flags": [sorted(x) for x in flags],
            "worst_ms": max(row["ms"] for row in rows),
            "status": [row.get("verification", {}).get("status") for row in rows],
        }
    return {
        "revision": report["revision"],
        "diagnostics": {
            name: {"clean": counts[name], "total": total} for name, total in COUNTS.items()
        },
        "cases": details,
        "factual_pass_rate": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    digest = aggregate(json.loads(args.report.read_text(encoding="utf8")))
    with args.output.open("x", encoding="utf8") as out:
        json.dump(digest, out, indent=2)
    print(json.dumps(digest["diagnostics"]))
