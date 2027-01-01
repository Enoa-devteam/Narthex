"""Reproduce B02 on the December Chinese snapshot without model inference."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from zim_pro import retrieval
from zim_pro.library.archive_pool import ArchivePool
from zim_pro.library.scanner import read_book
from zim_pro.trace import Trace

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fixture", type=Path, help="Write scores and titles to a NEW file")
    args = parser.parse_args()
    row = read_book(args.archive.resolve())
    if row["uuid"] != "fbcf707a-7a11-0110-c05e-3688a5b4a86b":
        parser.error("Expected the 2026-12 Chinese chemistry archive")
    plan = retrieval.Plan(
        ["钨 元素符号", "钨 原子序数", "元素信息", "钨 化学性质"],
        ["tungsten", "元素 素周 周期", "原子结构"],
    )
    ctx = SimpleNamespace(pool=ArchivePool())
    trace = Trace("metadata")
    trace.plan([row], [row], plan)
    candidates = {}
    retrieval.search_books(
        ctx, [row], retrieval.search_list(plan), 8, candidates, True, trace=trace
    )
    _, read = retrieval.rank(ctx, candidates, plan, {row["id"]}, 6, True, trace=trace)
    items = trace.data["candidates"]
    target = next(t for t in items if t["title"] == "钨")
    print(len(items), read, target)
    if (len(items), read, target["initial_rank"], target["weighted_rank"], target["reason"]) != (
        39,
        24,
        25,
        26,
        "read_limit",
    ):
        raise SystemExit("Ranking has changed from B02")
    # Replay the very same votes, with the original user question and title channel.
    improved = Trace("metadata")
    rerun = {}
    question = "钨的元素符号和原子序数是什么？请用中文简短回答并引用资料。"
    searches = retrieval.search_list(plan)
    retrieval.search_books(
        ctx,
        [row],
        searches,
        8,
        rerun,
        True,
        trace=improved,
        title_queries=tuple(retrieval.title_search.probes(question, searches)),
    )
    _, count = retrieval.rank(ctx, rerun, plan, {row["id"]}, 6, True, improved)
    after = next(t for t in improved.data["candidates"] if t["title"] == "钨")
    print("with exact title", len(rerun), count, after)
    if count > 24 or not after["reserved"] or after["reason"] != "selected":
        raise SystemExit("Exact title failed to retain the target")
    if args.fixture:
        with args.fixture.open("x", encoding="utf8") as out:
            json.dump(
                dict(
                    plan=trace.data["plan"],
                    book=row["id"],
                    candidates=[[c["title"], c["initial_score"]] for c in items],
                ),
                out,
                ensure_ascii=False,
                indent=2,
            )
            out.write("\n")
