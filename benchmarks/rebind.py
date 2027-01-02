"""Audit private replay logs against the exact source passages. Export counts and IDs only."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from libzim.reader import Archive

from zim_pro.ai import Source
from zim_pro.evidence import snapshot
from zim_pro.fields import enrich
from zim_pro.library.reader import read_article
from zim_pro.library.scanner import read_book
from zim_pro.verification import match_claim

from .bank import PROTOCOL, load, make_conflicts, protocol_for, verify_hash
from .review import aggregate


def expected_claim(case, path, claim):
    key = claim["property"]
    if key == "record":
        return (
            case["category"] == "conflict"
            and claim["subject"] == case["entity"]
            and case["fields"].get(path.rsplit("/", 1)[-1]) == claim["value"]
        )
    if key == "atomic_number":
        key = "number"
    if key in case.get("units", {}) and case["units"][key] != claim.get("unit"):
        return False
    if key == "melting_point":
        if not claim.get("unit") or (case.get("unit") and claim["unit"] != case["unit"]):
            return False
        if case.get("condition") and case["condition"] != claim.get("qualifier"):
            return False
    return case["fields"].get(key) == claim["value"]


def check_trial(case, row, lookup, counts, protocol=PROTOCOL):
    trace = row.get("trace", {})
    sources = {s["n"]: s for s in trace.get("sources", [])}
    scope = {b["id"]: b for b in trace.get("scope", [])}
    expected = {(protocol["archives"][lang]["book"], path) for lang, path in case["sources"]}
    issues = set()
    for s in sources.values():
        counts["inputs"] += 1
        if s.get("redacted") or hashlib.sha256(s["body"].encode()).hexdigest() != s["sha256"]:
            issues.add("input_digest")
        else:
            counts["matching_inputs"] += 1
    checks = {(x["n"], x["fragment"]) for x in row.get("citation_checks", []) if x["valid"]}
    found = defaultdict(set)
    for c in row.get("verification", {}).get("claims", []):
        counts["claims"] += 1
        n = c["n"]
        if n not in sources:
            issues.add("claim_without_input")
            continue
        s = sources[n]
        key = s["book"], s["path"]
        title, records, edition = lookup(*key)
        # The temporary synthetic archive receives a fresh UUID on every build.
        # Replay the frozen HTML with the UUID captured at request time.
        recorded = scope.get(s["book"], {})
        if s["book"] == protocol["archives"]["synthetic"]["book"]:
            edition = dict(edition, uuid=recorded.get("uuid"))
        if not edition["uuid"] or any(edition[k] != recorded.get(k) for k in ("uuid", "date")):
            issues.add("wrong_edition")
            continue
        source = Source(
            n,
            "library",
            title,
            "",
            path=s["path"],
            edition=edition,
            records=records,
            sent=s["body"],
        )
        entry = snapshot(source)
        page = dict(
            n=n, title=title, path=s["path"], edition=edition, records=records, body=s["body"]
        )
        if not (
            entry
            and c["source_id"] == entry["source_id"]
            and (n, c["fragment_id"]) in checks
            and any(
                f["fragment_id"] == c["fragment_id"] and f["quote"] in s["body"]
                for f in entry["fragments"]
            )
            and match_claim(c, [page])
        ):
            issues.add("unreproducible_claim")
            continue
        counts["rebound"] += 1
        wrong_subject = c["property"] != "record" and c["subject"] != title
        if key not in expected or wrong_subject or not expected_claim(case, s["path"], c):
            issues.add("unexpected_claim")
            continue
        counts["on_target"] += 1
        found[key].add(c["property"])
    for key in expected:
        needed = {"atomic_number" if k == "number" else k for k in case["fields"]}
        if case["category"] == "conflict":
            needed = {"record"}
        if not needed <= found[key]:
            issues.add("missing_evidence")
    lang = "zh" if re.search(r"[\u3400-\u9fff]", row.get("answer", "")) else "en"
    if lang != case["language"]:
        issues.add("reply_language")
    return issues


def audit(report, directory):
    suite = report["conditions"]["suite"]
    if suite not in (
        "acceptance45",
        "acceptance46",
        "acceptance47",
        "acceptance48",
        "acceptance49",
        "acceptance410",
        "acceptance411",
        "acceptance412",
    ):
        raise ValueError("This field mapping requires acceptance45 through acceptance412")
    protocol = protocol_for(suite)
    review = aggregate(report)
    cases = {c["id"]: c for c in load(suite)}
    counts = Counter()
    errors = defaultdict(set)
    archives = {}
    with TemporaryDirectory() as tmp:
        for lang, spec in protocol["archives"].items():
            path = (
                make_conflicts(Path(tmp), load(suite.replace("acceptance", "conflicts")))
                if lang == "synthetic"
                else directory / spec["file"]
            )
            verify_hash(path, spec)
            info = read_book(path)
            if info["date"] != spec["date"] or (
                lang != "synthetic" and info["uuid"] != spec["uuid"]
            ):
                raise ValueError("Archive edition mismatch")
            archives[spec["book"]] = (
                Archive(str(path.resolve())),
                {k: info[k] for k in ("uuid", "date", "language")},
            )

        @lru_cache(maxsize=128)
        def lookup(book, path):
            archive, edition = archives[book]
            article = read_article(archive, path)
            if not article or article.path != path:
                raise ValueError("Missing canonical article")
            item = {"excerpt": ""}
            enrich(item, article)
            return article.title, item["records"], edition

        for row in report["trials"]:
            case = cases[row["id"]]
            errors[row["id"]].update(check_trial(case, row, lookup, counts, protocol))
        archives.clear()
    for key, item in review["cases"].items():
        for flags in item["flags"]:
            errors[key].update(flags)
    return dict(
        revision=report["revision"],
        counts=counts,
        failures={k: sorted(v) for k, v in errors.items() if v},
        factual_pass_rate=None,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(json.loads(args.report.read_text(encoding="utf8")), args.directory)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
