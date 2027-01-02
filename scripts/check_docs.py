"""Offline navigation and project-state checks, runnable from any directory."""

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def local(root, path):
    path = path.resolve()
    if not path.is_relative_to(root) or not path.exists():
        raise ValueError(f"Missing or external path: {path}")
    return path


def validate(root):
    index = root / "docs/README.md"
    documents = [
        root / name
        for name in (
            "AGENTS.md",
            "README.md",
            "progress.md",
            "session-handoff.md",
            "benchmarks/README.md",
        )
    ]
    documents.extend(sorted((root / "docs").glob("*.md")))
    documents.extend(sorted((root / "docs/narthex").glob("*.md")))
    linked = set()
    for doc in documents:
        content = re.sub(r"^```.*?^```", "", doc.read_text(encoding="utf8"), flags=re.M | re.S)
        for target in re.findall(r"\]\(([^)\n]+)\)", content):
            url = urlsplit(target.split(" ", 1)[0])
            if url.scheme or not url.path:
                continue
            path = local(root, doc.parent / unquote(url.path))
            if doc == index or doc == root / "benchmarks/README.md":
                linked.add(path)
    for doc in (root / "docs/narthex").glob("*.md"):
        if doc not in linked:
            raise ValueError(f"Add to the docs or benchmark index: {doc.name}")
    features = json.loads((root / "feature_list.json").read_text(encoding="utf8"))["features"]
    ids = {row["id"]: row for row in features}
    if not ids or len(ids) != len(features):
        raise ValueError("Empty or duplicate features")
    done = set()

    def visit(key, stack):
        if key in done:
            return
        if key not in ids or key in stack:
            raise ValueError(f"Missing or cyclic dependency: {key}")
        row = ids[key]
        if row["status"] not in {"not-started", "in-progress", "blocked", "done"}:
            raise ValueError(f"Invalid status for {key}")
        for dep in row["dependencies"]:
            visit(dep, stack | {key})
            if row["status"] == "done" and ids[dep]["status"] != "done":
                raise ValueError(f"Unfinished dependency: {dep}")
        if row["status"] == "done" and not local(root, root / row["evidence"]).is_file():
            raise ValueError(f"Missing evidence for {key}")
        done.add(key)

    for key in ids:
        visit(key, set())
    print(f"OK: {len(documents)} guides, {len(ids)} features")


if __name__ == "__main__":
    validate(ROOT)
