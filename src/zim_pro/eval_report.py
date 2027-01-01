"""Offline benchmark diagnostics. No automatic claim of factual correctness."""

import math
import re
import unicodedata
from collections import Counter, defaultdict


def percentile(values, q):
    values = sorted(v for v in values if v is not None)
    return values[math.ceil(q * len(values)) - 1] if values else None


def fields_missing(answer, fields):
    plain = unicodedata.normalize("NFKC", re.sub(r"\[\d+\]", "", answer))
    missing = []
    for name, value in fields.items():
        pattern = re.escape(value)
        if value.isascii():
            pattern = rf"(?<![A-Za-z0-9]){pattern}(?![A-Za-z0-9])"
        if not re.search(pattern, plain, 0 if name in {"symbol", "formula"} else re.I):
            missing.append(name)
    return missing


def summarize(runs):
    groups = defaultdict(list)
    for row in runs:
        groups[row["id"]].append(row)
    categories = defaultdict(Counter)
    cases = {}
    for key, rows in groups.items():
        counts = categories[rows[0]["category"]]
        counts["questions"] += 1
        errors = sorted({x for row in rows for x in row["errors"]})
        complete = [row["phase"] for row in rows] == ["app_cold", "warm", "warm"]
        if not complete:
            errors.append("incomplete_trials")
        counts["completed_all_trials"] += int(complete and not any(r["failure"] for r in rows))
        if rows[0].get("reference_count"):
            counts["with_target"] += 1
            counts["target_selected_all_trials"] += int(
                complete
                and not any(r["failure"] for r in rows)
                and "target_not_selected" not in errors
            )
        counts["diagnostic_pass_all_trials"] += int(not errors)
        counts["manual_review_pending"] += int(rows[0]["mode"] == "real")
        cases[key] = {"worst_ms": max(r["ms"] for r in rows), "errors": errors}
    durations = [r["ms"] for r in runs]

    def latency(values):
        return {"p50": percentile(values, 0.50), "p95": percentile(values, 0.95)}

    return {
        "categories": dict(categories),
        "cases": cases,
        "failed_trials": sum(bool(r["errors"]) for r in runs),
        "error_counts": Counter(e for r in runs for e in r["errors"]),
        "end_to_end_ms": latency(durations),
        "first_text_ms": latency([r["first_ms"] for r in runs]),
        "by_phase_ms": {
            p: latency([r["ms"] for r in runs if r["phase"] == p]) for p in ("app_cold", "warm")
        },
        "stages_ms": {
            k: latency([r.get("stages_ms", {}).get(k) for r in runs])
            for k in ("plan", "search", "extract", "generate", "verify")
        },
        "peak_app_rss_bytes": max((r.get("peak_rss", 0) for r in runs), default=0),
        "peak_device_mib": max(
            (r["device_mib"] for r in runs if r.get("device_mib") is not None), default=None
        ),
        "factual_pass_rate": None,
    }


def compare(before, after):
    """Version differences are allowed. Do not mix engines, protocols or fixtures."""
    if before["conditions"] != after["conditions"]:
        raise ValueError("Different run conditions")
    a = before["summary"]["cases"]
    b = after["summary"]["cases"]
    if a.keys() != b.keys():
        raise ValueError("Different cases")
    return {
        key: {
            "new_errors": sorted(set(b[key]["errors"]) - set(a[key]["errors"])),
            "resolved": sorted(set(a[key]["errors"]) - set(b[key]["errors"])),
            "worst_ms_delta": round(b[key]["worst_ms"] - a[key]["worst_ms"], 2),
        }
        for key in a
    }
