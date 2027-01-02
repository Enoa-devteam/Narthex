"""Per-answer, opt-in retrieval evidence. No prompts, reasoning or provider objects."""

import hashlib
import json
import re
from typing import Any

from .db import Database

# Keep structured credentials out even if a source contains a configuration example.
SECRET = re.compile(
    r"(?i)\b(?:bearer\s+|(?:api[_ -]?key|access[_ -]?token|password|secret)"
    r"""["']?\s*[:=]\s*["']?)[^\s,"'<>]+|\bsk-[a-zA-Z0-9_-]{12,}"""
)


class Trace:
    def __init__(self, mode: str):
        self.mode = mode
        self.data: dict[str, Any] = {
            "schema": 1,
            "mode": mode,
            "searches": [],
            "candidates": [],
            "sources": [],
        }
        self.by_key = {}

    def plan(self, scope, focus, plan):
        self.data.update(
            scope=[{k: b.get(k) for k in ("id", "uuid", "date")} for b in scope],
            focus=[b["id"] for b in focus],
            plan=dict(
                queries=plan.queries,
                keywords=plan.keywords,
                books=plan.books,
                local_fallback=bool(plan.note),
                spans=getattr(plan, "structure", {}),
            ),
        )

    def search(self, book, query, attempt, weight, mode, hits):
        self.data["searches"].append(
            dict(book=book, query=query, attempt=attempt, weight=weight, mode=mode, hits=hits)
        )

    def initial(self, candidates, limit, per_book):
        self.data.update(read_limit=limit, per_book=per_book)
        for pos, (key, c) in enumerate(sorted(candidates.items(), key=lambda e: -e[1]["score"]), 1):
            entry = dict(
                book=key[0],
                path=key[1],
                title=c["title"],
                found_by=sorted(c["found_by"]),
                initial_rank=pos,
                initial_score=c["score"],
                reason="read_limit",
            )
            self.by_key[key] = entry
            self.data["candidates"].append(entry)

    def mark(self, c, **fields):
        self.by_key[(c["row"]["id"], c["path"])].update(fields)

    def input(self, source, body, truncated):
        row = dict(
            n=source.n,
            book=source.book,
            path=source.path,
            characters=len(body),
            sha256=hashlib.sha256(body.encode()).hexdigest(),
            truncated=truncated,
            precision=source.precision,
            locators=[r["locator"] for r in source.records if r["quote"] in body],
        )
        if self.mode == "passages":
            row["body"] = body
        self.data["sources"].append(row)

    def save(self, db: Database, message_id: int, secret: str | None):
        def clean(value):
            if isinstance(value, str):
                if secret:
                    value = value.replace(secret, "[redacted]")
                return SECRET.sub("[redacted]", value)
            if isinstance(value, list):
                return [clean(x) for x in value]
            if isinstance(value, dict):
                return {k: clean(v) for k, v in value.items()}
            return value

        payload = clean(self.data)
        for row, original in zip(payload["sources"], self.data["sources"], strict=True):
            row["sha256"] = original["sha256"]
            row["redacted"] = row.get("body") != original.get("body")
        db.execute(
            "INSERT INTO retrieval_traces(message_id, payload) VALUES (?, ?)",
            (message_id, json.dumps(payload, ensure_ascii=False)),
        )
