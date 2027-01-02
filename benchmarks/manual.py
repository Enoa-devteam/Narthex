"""Build a private offline review sheet or score a completed review against its replay."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from .bank import load
from .review import aggregate


def packet(report):
    aggregate(report)  # Check the frozen corpus, modes, sessions and all three phases.
    cases = {x["id"]: x for x in load(report["conditions"]["suite"])}
    items = []
    for row in report["trials"]:
        sources = {s["n"]: s for s in row.get("trace", {}).get("sources", [])}
        claims = []
        for c in row.get("verification", {}).get("claims", []):
            n = c["n"]
            s = sources[n]
            anchor = row.get("anchors", {}).get(str(n), {})
            point = next(
                (p for p in anchor.get("points", []) if p["fragment"] == c["fragment_id"]), None
            )
            if (
                not point
                or anchor["page"] != c["source_id"]
                or s.get("redacted")
                or hashlib.sha256(s["body"].encode()).hexdigest() != s["sha256"]
            ):
                raise ValueError("Missing anchor or mismatched input")
            claims.append(
                dict(
                    fact=c,
                    book=s["book"],
                    path=s["path"],
                    date=anchor["date"],
                    locator=point["locator"],
                    body=s["body"],
                )
            )
        items.append(
            dict(
                case=row["id"],
                question=cases[row["id"]]["question"],
                category=cases[row["id"]]["category"],
                references=cases[row["id"]]["fields"],
                choices=[
                    dict(title=c["subject"], body=sources[c["n"]]["body"], n=c["n"])
                    for c in row.get("verification", {}).get("choices", [])
                ],
                answer=row.get("answer", ""),
                claims=claims,
            )
        )
    # Bind decisions to trial order, responses and evidence, not just the question bank.
    fingerprint = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    return dict(revision=report["revision"], fingerprint=fingerprint, items=items)


def sheet(data):
    template = Path(__file__).with_name("manual.html").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return template.replace("__REPLAY__", payload)


def score(data, review):
    reviewer = review.get("reviewer")
    if (
        review.get("fingerprint") != data["fingerprint"]
        or not isinstance(reviewer, str)
        or not reviewer.strip()
    ):
        raise ValueError("Require the matching replay and reviewer")
    results = defaultdict(list)
    facts = Counter()
    rulings = []
    for item, decision in zip(data["items"], review["decisions"], strict=True):
        choices = decision["claims"]
        extra = decision.get("uncited")
        if (
            not isinstance(choices, list)
            or len(choices) != len(item["claims"])
            or type(extra) is not int
            or extra < 0
            or any(choice not in ("pass", "fail") for choice in [decision["answer"], *choices])
        ):
            raise ValueError("All answers and claims need explicit decisions")
        ruling = decision.get("ruling", "")
        if ruling not in ("", "refusal", "clarification", "defect"):
            raise ValueError("Invalid ruling")
        if ruling:
            note = decision.get("note")
            if not isinstance(note, str) or not note.strip():
                raise ValueError("A special ruling needs a reason")
            rulings.append(
                dict(
                    case=item["case"],
                    trial=len(results[item["case"]]) + 1,
                    ruling=ruling,
                    note=note,
                )
            )
        results[item["case"]].append(
            ruling != "defect"
            and not extra
            and decision["answer"] == "pass"
            and "fail" not in choices
        )
        facts["uncited"] += extra
        facts.update(choices)
    return dict(
        reviewer=reviewer,
        rulings=rulings,
        fingerprint=data["fingerprint"],
        revision=data["revision"],
        passed=sorted(k for k, v in results.items() if all(v)),
        failed=sorted(k for k, v in results.items() if not all(v)),
        uncited=facts["uncited"],
        supported=facts["pass"],
        claims=facts.total(),
        reviewed_claim_rate=facts["pass"] / facts.total() if facts.total() else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--decisions", type=Path)
    args = parser.parse_args()
    data = packet(json.loads(args.report.read_text(encoding="utf8")))
    if args.decisions:
        decisions = json.loads(args.decisions.read_text(encoding="utf8"))
        content = json.dumps(score(data, decisions), ensure_ascii=False, indent=2)
    else:
        content = sheet(data)
    with args.output.open("x", encoding="utf8") as output:
        output.write(content)


if __name__ == "__main__":
    main()
