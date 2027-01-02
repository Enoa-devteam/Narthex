"""One matched-pair diagnostic per historical description. Private output, no release score."""

import argparse
import asyncio
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from zim_pro import logs, retrieval
from zim_pro.config import Config
from zim_pro.evaluate import load_cases, run_trial
from zim_pro.main import create_app

from .bank import ROOT
from .review import trial_flags


def validate_arm(trace, scope, enable):
    if not enable:
        if "vectors" in trace:
            raise ValueError("Unexpected vectors in native arm")
        return
    records = trace.get("vectors", {}).get("books", [])
    if {r["book"] for r in records} != scope or not all(
        r["state"] == "ok" and r["hits"] for r in records
    ):
        raise ValueError("Vector index unavailable or out of scope")


async def compare_case(case, books, config, vector_first, rotation=None):
    # Plan once with the real model. Reuse a pristine copy even if the first call enriches it.
    plans = []
    planner = retrieval.plan

    async def shared(*args, **kwargs):
        if not plans:
            plans.append(await planner(*args, **kwargs))
        return copy.deepcopy(plans[0])

    rows = {}
    if rotation is None:
        arms = ["hybrid", "native"] if vector_first else ["native", "hybrid"]
    else:
        arms = ["hybrid", "native", "adaptive"]
        arms = arms[rotation:] + arms[:rotation]
    for arm in arms:
        enable = arm != "native"
        with (
            TemporaryDirectory() as temp,
            patch.object(logs, "setup"),
            patch.object(retrieval, "plan", shared),
        ):
            cfg = config.model_copy(
                update={
                    "state_dir": Path(temp),
                    "vector_policy": "adaptive" if arm == "adaptive" else "always",
                    "vector_dir": config.vector_dir if enable else None,
                }
            )
            app = create_app(cfg)
            async with app.router.lifespan_context(app):
                row = await run_trial(app, case, books, "real", "app_cold", False, False, True)
        if row["failure"] or not row.get("trace"):
            raise ValueError("Missing complete paired request")
        audit = row["trace"].get("vectors", {})
        if arm == "adaptive" and audit.get("policy") != "adaptive":
            raise ValueError("Missing adaptive decision")
        if arm == "adaptive" and audit.get("attempted") is False:
            if (
                audit.get("reason") != "literal_coverage"
                or audit.get("books")
                or audit.get("fallback")
            ):
                raise ValueError("Unexplained skip")
        else:
            validate_arm(row["trace"], {books[k] for k in case["scope"]}, enable)
        rows[arm] = row
    if (
        not plans
        or any(r["plan"] != rows["native"]["plan"] for r in rows.values())
        or len({r["chat"] for r in rows.values()}) != len(rows)
    ):
        raise ValueError("Unmatched requests")
    return rows


async def compare(data, suite, adaptive=False):
    cases, books, protocol = load_cases(ROOT, suite, data)
    selected = [c for c in cases if c["category"] == "fuzzy" or c["id"] == "E081"]
    if adaptive:
        selected.extend([c for c in cases if c["category"] == "direct"][:3])
        selected.extend([c for c in cases if c["category"] == "bilingual"][:2])
    config = Config(
        _env_file=None, offline=True, data_dir=data.resolve(), admin_token=None, redis_url=None
    )
    if not getattr(config, "vector_dir", None):
        raise ValueError("Configure KIWIX_VECTOR_DIR and install the hybrid retrieval change")
    results = {}
    for i, c in enumerate(selected):
        pair = await compare_case(c, books, config, bool(i % 2), i % 3 if adaptive else None)
        for r in pair.values():
            r["flags"] = sorted(trial_flags(c, r, protocol["archives"]))
        results[c["id"]] = pair
        print(c["id"], {k: v["flags"] for k, v in pair.items()}, flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    suites = ["acceptance48", "acceptance49"]
    if (ROOT / "protocol410.json").exists():
        suites.append("acceptance410")
    if (ROOT / "protocol411.json").exists():
        suites.append("acceptance411")
    if (ROOT / "protocol412.json").exists():
        suites.append("acceptance412")
    parser.add_argument("--suite", choices=suites, default="acceptance48")
    parser.add_argument(
        "--adaptive",
        action="store_true",
        help="Also run the adaptive arm and five direct/bilingual controls",
    )
    args = parser.parse_args()
    result = asyncio.run(compare(args.data, args.suite, args.adaptive))
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False)
