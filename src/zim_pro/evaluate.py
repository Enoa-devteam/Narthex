"""Run in a standalone process from a checkout. No engine is invoked in fixed mode."""

import argparse
import asyncio
import hashlib
import json
import re
import subprocess
import threading
import time
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import quote

import httpx
import psutil

from . import local_model, logs, providers, retrieval
from .api.ai import Question
from .config import Config
from .eval_report import compare, fields_missing, summarize
from .library.scanner import read_book
from .main import create_app


class Resources:
    def __init__(self, gpu):
        self.proc = psutil.Process()
        self.gpu = gpu
        self.peak = 0
        self.vram = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.sample, daemon=True)

    def sample(self):
        next_gpu = 0
        while not self.stop.is_set():
            self.peak = max(self.peak, self.proc.memory_info().rss)
            if self.gpu and time.monotonic() >= next_gpu:
                try:
                    # Total usage on the busiest device, including unrelated workloads.
                    output = subprocess.check_output(
                        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                        timeout=2,
                        text=True,
                        stderr=subprocess.DEVNULL,
                    )
                    self.vram = max(self.vram or 0, max(map(int, output.splitlines())))
                except (OSError, ValueError, subprocess.SubprocessError):
                    self.gpu = False
                next_gpu = time.monotonic() + 1
            self.stop.wait(0.05)

    def __enter__(self):
        self.io = self.proc.io_counters()
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.peak = max(self.peak, self.proc.memory_info().rss)
        end = self.proc.io_counters()
        self.io_delta = {
            k: getattr(end, k) - getattr(self.io, k) for k in ["read_bytes", "write_bytes"]
        }


def fixed(stack, case, smoke):
    async def ready(_):
        return local_model.Status("ready", "mock")

    async def plan(*args):
        data = case["baseline"]
        return retrieval.Plan(data["queries"], data["keywords"])

    async def stream(provider, model, messages):
        if smoke:
            body = messages[-1]["content"]
            if '<source id="1"' in body and "hydration" in body:
                yield "text", "Water [1]"
            else:
                yield "text", "No evidence."
        else:
            yield "text", "[fixed retrieval only]"

    stack.enter_context(patch.object(local_model, "probe", ready))
    stack.enter_context(patch.object(retrieval, "plan", plan))
    stack.enter_context(patch.object(providers, "stream_chat", stream))


def smoke_cases():
    return [
        dict(
            id=key,
            entity=key,
            category="direct" if path else "absent",
            question=f"What does the library say about {key}?",
            scope=["sample"],
            fields={"name": "Water"} if path else {},
            sources=[["sample", path]] if path else [],
            baseline=dict(queries=[key], keywords=[]),
        )
        for key, path in [("hydration", "A/water"), ("absentwordxyz", "")]
    ]


def elapsed(start):
    return round(1000 * (time.perf_counter() - start), 2)


class Events:
    """Timestamp SSE frames at ASGI send time, before the in-process client buffers them."""

    def __init__(self, app):
        self.app = app
        self.frames = []
        self.started = 0

    async def __call__(self, scope, receive, send):
        async def capture(message):
            if message["type"] == "http.response.body" and scope["path"] == "/api/ai/ask":
                raw = message.get("body", b"")
                if raw.startswith(b"event: "):
                    name, line = raw.decode().strip().split("\n", 1)
                    if name != "event: thinking":
                        self.frames.append((elapsed(self.started), name[7:], json.loads(line[6:])))
            await send(message)

        await self.app(scope, receive, capture)


async def run_trial(app, case, books, mode, phase, smoke, gpu, passages=False):
    events = Events(app)
    row = dict(
        id=case["id"],
        category=case["category"],
        phase=phase,
        mode=mode,
        first_ms=None,
        errors=[],
        failure=None,
        stages_ms={},
        sources=[],
        answer="",
    )
    expected = {(books[k], p) for k, p in case["sources"]}
    row["reference_count"] = len(expected)
    scope = [books[k] for k in case["scope"]]
    request = dict(question=case["question"], book=scope[0] if len(scope) == 1 else "", web="off")
    traced = "trace" in Question.model_fields
    if traced:
        request["trace"] = "passages" if passages else "metadata"
    with Resources(gpu) as meter:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=events), base_url="http://testserver", trust_env=False
        ) as client:
            events.started = time.perf_counter()
            try:
                response = await client.post("/api/ai/ask", json=request)
                row["ms"] = elapsed(events.started)
                if response.status_code != 200:
                    detail = response.json().get("detail", "")
                    state = detail.split(":")[0] if isinstance(detail, str) else ""
                    row["failure"] = (
                        state if re.fullmatch("[a-z_]+", state) else f"http_{response.status_code}"
                    )
                await inspect_events(
                    client, case, expected, row, events.frames, traced, smoke, passages
                )
            except Exception as exc:
                row["failure"] = type(exc).__name__
                row.setdefault("ms", elapsed(events.started))
    if row["failure"]:
        row["errors"].append(row["failure"])
    row.update(peak_rss=meter.peak, device_mib=meter.vram, io_bytes=meter.io_delta)
    return row


async def inspect_events(client, case, expected, row, frames, traced, smoke, passages=False):
    starts = {}
    done = False
    generate = None
    phases = row["stages_ms"]
    for ms, name, value in frames:
        if name == "chat":
            row["chat"] = value["id"]
        elif name == "step":
            idx = value["index"]
            if value["state"] == "running":
                key = (
                    "plan"
                    if value["tool"] == "plan"
                    else ("extract" if value["title"].startswith("Reading") else "search")
                )
                starts[idx] = (key, ms)
            elif idx in starts:
                k, start = starts[idx]
                phases[k] = round(phases.get(k, 0) + ms - start, 2)
        elif name == "sources":
            row["sources"] = [{k: s[k] for k in ("n", "book", "path")} for s in value["sources"]]
        elif name == "status" and value.startswith("Writing"):
            generate = ms
        elif name in ("delta", "replace"):
            row["answer"] = (row["answer"] if name == "delta" else "") + value
            if row["first_ms"] is None and value.strip():
                row["first_ms"] = ms
        elif name == "anchors":
            row["anchors"] = value
        elif name == "verification":
            row["verification"] = value
        elif name == "error":
            code = str(value).partition(":")[0]
            row["failure"] = (
                code
                if code in {"timeout", "resource_exhausted", "vocabulary_missing", "model_error"}
                else "generation_error"
            )
        elif name == "done":
            done = True
            if generate is not None:
                phases["generate"] = round(ms - generate, 2)
    if row["failure"]:
        return
    if not done or not row.get("chat") or not row["answer"].strip():
        row["failure"] = "incomplete_stream"
        return
    verify = time.perf_counter()
    if traced:
        response = await client.get("/api/ai/chats/" + row["chat"] + "/traces")
        record = response.raise_for_status().json()[-1]
        if passages:
            if record["mode"] != "passages":
                raise ValueError("Requested passages were not recorded")
            row["trace"] = record
        row["plan"] = record.get("plan")
        row["estimated_input_tokens"] = record.get("estimated_input_tokens")
        if record.get("plan", {}).get("local_fallback"):
            row["errors"].append("planner_fallback")
        # The regression and acceptance banks ask about the collection, even on negatives.
        if row["mode"] == "real" and not record["searches"]:
            row["errors"].append("search_skipped")
        if any(s["mode"] in {"failed", "unreadable"} for s in record["searches"]):
            row["errors"].append("partial_search")
        row["read"] = [[c["book"], c["canonical"]] for c in record["candidates"] if c.get("read")]
        row["input"] = [[s["book"], s["path"]] for s in record["sources"]]
        if expected - set(map(tuple, row["read"])):
            row["errors"].append("target_not_read")
        if expected - set(map(tuple, row["input"])):
            row["errors"].append("target_not_in_prompt")
    sources = {s["n"]: (s["book"], s["path"]) for s in row["sources"]}
    if expected - set(sources.values()):
        row["errors"].append("target_not_selected")
    if row["mode"] == "real" or smoke:
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", row["answer"])}
        row["cited"] = sorted(cited)
        if traced:
            sent = {s["n"]: (s["book"], s["path"]) for s in record["sources"]}
            if any(sent.get(n) != sources[n] for n in cited & sources.keys()):
                row["errors"].append("citation_not_in_prompt")
        if expected and not cited:
            row["errors"].append("no_citation")
        if expected - {sources.get(n) for n in cited}:
            row["errors"].append("target_not_cited")
        for number in cited:
            if number not in sources:
                row["errors"].append("invalid_citation")
                continue
            book, path = sources[number]
            page = await client.get(
                f"/content/{quote(book, safe='')}/{quote(path)}", follow_redirects=True
            )
            if page.status_code != 200 or not page.content:
                row["errors"].append("unreadable_citation")
            if "anchors" in row:
                anchor = row["anchors"].get(str(number))
                if not anchor:
                    row["errors"].append("unbound_citation")
                    continue
                for point in anchor["points"] or [{"locator": {"kind": "article"}}]:
                    params = {"nx_source": anchor["page"]}
                    located = point["locator"]["kind"] != "article"
                    if located:
                        params["nx_fragment"] = point["fragment"]
                    opened = await client.get(
                        f"/content/{quote(book, safe='')}/{quote(path)}", params=params
                    )
                    valid = opened.status_code == 200 and bool(opened.content)
                    if located:
                        valid = valid and b'id="narthex-passage"' in opened.content
                    row.setdefault("citation_checks", []).append(
                        {
                            "n": number,
                            "kind": point["locator"]["kind"],
                            "valid": valid,
                            "fragment": point.get("fragment"),
                        }
                    )
                    if not valid:
                        row["errors"].append("citation_location_failed")
        row["missing_fields"] = fields_missing(row["answer"], case["fields"])
        if row["missing_fields"]:
            row["errors"].append("missing_fields")
        if smoke and not expected and (cited or row["answer"] != "No evidence."):
            row["errors"].append("unexpected_answer")
    phases["verify"] = elapsed(verify)


async def execute(cases, books, cfg, mode, smoke=False, gpu=False, passages=False):
    """Separate app/SQLite for each case, three distinct conversations in one app."""
    if passages and "trace" not in Question.model_fields:
        raise ValueError("Passage export requires retrieval tracing (#5)")
    results = []
    seen = set()
    for case in cases:
        with ExitStack() as stack:
            state = Path(stack.enter_context(TemporaryDirectory()))
            stack.enter_context(patch.object(logs, "setup"))
            if mode == "fixed":
                fixed(stack, case, smoke)
            start = time.perf_counter()
            app = create_app(cfg.model_copy(update={"state_dir": state}))
            async with app.router.lifespan_context(app):
                startup = elapsed(start)
                for phase in ("app_cold", "warm", "warm"):
                    row = await run_trial(app, case, books, mode, phase, smoke, gpu, passages)
                    row["startup_ms"] = startup if phase == "app_cold" else 0
                    if chat := row.get("chat"):
                        if chat in seen:
                            raise ValueError("Conversation reused")
                        seen.add(chat)
                    results.append(row)
                    print(f"Completed {case['id']} {phase} in {row['ms']} ms", flush=True)
    return results


def load_cases(bank, suite, data):
    if suite == "smoke":
        return (
            smoke_cases(),
            {"sample": "sample"},
            {"sample": read_book(data / "sample.zim")["uuid"]},
        )
    if suite in ("acceptance48", "acceptance49", "acceptance410", "acceptance411", "acceptance412"):
        from benchmarks.bank import protocol_for, verify_hash

        protocol = protocol_for(suite)
    else:
        protocol = json.loads((bank / "protocol.json").read_text(encoding="utf8"))
    cases = [
        json.loads(line)
        for line in (bank / (suite + ".jsonl")).read_text(encoding="utf8").splitlines()
    ]
    if len(cases) != (7 if suite == "regression" else 100):
        raise ValueError("Wrong suite size")
    specs = protocol["archives"]
    expected = {specs[k]["file"] for k in ("zh", "en")}
    if {p.name for p in data.rglob("*.zim")} != expected:
        raise ValueError("Use a directory with exactly the two frozen suite archives")
    for k in ("zh", "en"):
        spec = specs[k]
        if suite in (
            "acceptance48",
            "acceptance49",
            "acceptance410",
            "acceptance411",
            "acceptance412",
        ):
            verify_hash(data / spec["file"], spec)
        book = read_book(data / spec["file"])
        if book["uuid"] != spec["uuid"] or book["date"] != spec["date"]:
            raise ValueError(f"Wrong archive version: {k}")
    return cases, {k: v["book"] for k, v in specs.items()}, protocol


async def evaluate(args):
    smoke = args.suite == "smoke"
    if smoke and args.mode != "fixed":
        raise ValueError("Smoke tests use a mock only")
    if (
        args.suite
        in (
            "acceptance",
            "acceptance45",
            "acceptance46",
            "acceptance47",
            "acceptance48",
            "acceptance49",
            "acceptance410",
            "acceptance411",
            "acceptance412",
        )
        and args.mode != "real"
    ):
        raise ValueError("Independent cases have no frozen planner output")
    data = Path("tests/fixtures") if smoke else args.data
    if not data or not data.is_dir():
        raise ValueError("Supply --data with the two suite archives")
    cases, books, protocol = load_cases(args.bank, args.suite, data)
    if args.suite in (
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
        from benchmarks.bank import ROOT, make_conflicts, replay_conflicts

        if args.bank.resolve() != ROOT:
            raise ValueError("Acceptance requires the matching checked-out bank")
        protocol["synthetic_cases"] = replay_conflicts(args.suite, cases)
    cfg = Config(
        _env_file=None, offline=True, data_dir=data.resolve(), admin_token=None, redis_url=None
    )
    settings = {"engine": "fixed", "model": "mock"}
    if args.mode == "fixed":
        cfg.local_model = "mock"
    else:
        if not cfg.local_model:
            raise ValueError("Set KIWIX_LOCAL_MODEL for live evaluation")
        status = await local_model.probe(cfg)
        settings = dict(
            engine=cfg.local_engine,
            model=cfg.local_model,
            context=status.context,
            temperature=cfg.local_temperature,
            reasoning=cfg.local_reasoning,
            timeout=cfg.local_timeout,
            instance_state=status.state,
        )
    material = json.dumps([protocol, cases], sort_keys=True).encode()
    conditions = dict(
        suite=args.suite,
        mode=args.mode,
        settings=settings,
        corpus=hashlib.sha256(material).hexdigest(),
        snapshots=protocol.get("archives", protocol),
        traced="trace" in Question.model_fields,
        cache=args.cache,
        libzim=version("libzim"),
        gpu_sampling=args.gpu,
        passages=args.passages,
    )
    rows = await execute(
        [c for c in cases if c["category"] != "conflict"],
        books,
        cfg,
        args.mode,
        smoke,
        args.gpu,
        args.passages,
    )
    if args.suite in (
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
        with TemporaryDirectory() as tmp:
            cfg.data_dir = Path(tmp)
            make_conflicts(cfg.data_dir, protocol["synthetic_cases"])
            rows += await execute(
                [c for c in cases if c["category"] == "conflict"],
                books,
                cfg,
                args.mode,
                False,
                args.gpu,
                args.passages,
            )
    return dict(
        schema=1,
        revision=args.revision,
        conditions=conditions,
        summary=summarize(rows),
        trials=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=[
            "smoke",
            "regression",
            "acceptance",
            "acceptance45",
            "acceptance46",
            "acceptance47",
            "acceptance48",
            "acceptance49",
            "acceptance410",
            "acceptance411",
            "acceptance412",
        ],
        default="smoke",
    )
    parser.add_argument("--mode", choices=["fixed", "real"], default="fixed")
    parser.add_argument("--bank", type=Path, default=Path("benchmarks"))
    parser.add_argument("--data", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--cache", default="unknown")
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument(
        "--passages",
        action="store_true",
        help="Include private evidence text in the local report (requires #5)",
    )
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Refusing to overwrite an existing report")
    report = asyncio.run(evaluate(args))
    if args.compare:
        report["diff"] = compare(json.loads(args.compare.read_text(encoding="utf8")), report)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x", encoding="utf8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    print(json.dumps(report["summary"], ensure_ascii=False))
    if any(t["failure"] for t in report["trials"]) or (
        args.suite == "smoke" and report["summary"]["failed_trials"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
