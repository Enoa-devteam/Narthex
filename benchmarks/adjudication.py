"""Reconcile independent reviews. Keep disagreements unscored until explicitly resolved."""

import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

from .manual import packet, score


def identity(name):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Reviewer required")
    return unicodedata.normalize("NFKC", name).strip().casefold()


def decision(row):
    return row["answer"], row["claims"], row["uncited"], row.get("ruling", "")


def reconcile(data, left, right, resolution=None):
    scores = [score(data, review) for review in (left, right)]
    names = {identity(s["reviewer"]) for s in scores}
    if len(names) != 2:
        raise ValueError("Distinct reviewers required")
    disputes = {}
    combined = []
    for i, (a, b) in enumerate(zip(left["decisions"], right["decisions"], strict=True)):
        combined.append(a)
        if decision(a) != decision(b):
            disputes[str(i + 1)] = dict(case=data["items"][i]["case"], left=a, right=b)
    pair_id = hashlib.sha256(json.dumps([left, right], sort_keys=True).encode()).hexdigest()
    out = dict(
        fingerprint=data["fingerprint"],
        pair_id=pair_id,
        reviews=scores,
        disputes=disputes,
        final=None,
    )
    if disputes and resolution is None:
        return out
    if resolution is not None:
        choices = resolution["choices"]
        if (
            resolution["fingerprint"] != data["fingerprint"]
            or resolution.get("pair_id") != pair_id
            or identity(resolution["reviewer"]) in names
            or not isinstance(choices, dict)
            or set(choices) != set(disputes)
        ):
            raise ValueError("Independent resolution required for every dispute")
        for index, entry in choices.items():
            side, reason = entry["side"], entry["reason"]
            if side not in ("left", "right") or not isinstance(reason, str) or not reason.strip():
                raise ValueError("Each choice requires a side and reason")
            combined[int(index) - 1] = disputes[index][side]
        out["resolution"] = resolution
    out["final"] = score(
        data, dict(reviewer="joint", fingerprint=data["fingerprint"], decisions=combined)
    )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("report", "left", "right", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--resolution", type=Path)
    args = parser.parse_args()

    def read(path):
        return json.loads(path.read_text(encoding="utf8"))

    result = reconcile(
        packet(read(args.report)),
        read(args.left),
        read(args.right),
        read(args.resolution) if args.resolution else None,
    )
    with args.output.open("x", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    if result["final"] is None:
        raise SystemExit("Open disputes. No joint score issued.")


if __name__ == "__main__":
    main()
