"""Run this checkout, reporting the exact inputs instead of using an installed CLI."""

import argparse
import hashlib
import json
import os
import sys
from importlib.metadata import version
from pathlib import Path

import uvicorn

import zim_pro
from zim_pro.config import Config
from zim_pro.library import reader, search
from zim_pro.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--data", type=Path, required=True)
    args.add_argument("--port", type=int, default=8084)
    args.add_argument("--check", action="store_true")
    args.add_argument("--probe", action="append", default=[], metavar="BOOK_ID=QUERY")
    opts = args.parse_args()
    module = Path(zim_pro.__file__).resolve()
    if module.parent != ROOT / "src" / "zim_pro":
        raise SystemExit(f"Expected this checkout, got {module}")
    web = ROOT / "web" / "dist"
    index = web / "index.html"
    if not index.is_file():
        raise SystemExit("Build web/dist first with -Prepare")
    cfg = Config(
        _env_file=None,
        data_dir=opts.data.resolve(),
        state_dir=ROOT / "state" / "source",
        web_dir=web,
        host="127.0.0.1",
        port=opts.port,
    )
    app = create_app(cfg)
    ctx = app.state.ctx
    ctx.scanner.scan()
    books = ctx.db.all("SELECT id, filename, date, uuid, error FROM books")
    settings = ctx.db.get_settings()
    print(
        json.dumps(
            {
                "module": str(module),
                "python": sys.version,
                "libzim": version("libzim"),
                "index_sha256": hashlib.sha256(index.read_bytes()).hexdigest(),
                "provider": settings["ai_provider"],
                "model": settings["ai_model"],
                "requested_context": os.getenv("KIWIX_LOCAL_CONTEXT") or "unknown",
                "books": books,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    for pair in opts.probe:
        book, _, query = pair.partition("=")
        _, archive = ctx.archive(book)
        titles = search.suggest(archive, query)
        total, hits = search.fulltext(archive, query)
        paths = {hit["path"] for hit in hits}
        match = next((t for t in titles if t["path"] in paths), None)
        article = reader.read_article(archive, match["path"]) if match else None
        if not article or not article.content:
            raise SystemExit(f"{pair}: need overlapping title and full-text hits and readable text")
        print(
            pair,
            "titles",
            len(titles),
            "estimated_hits",
            total,
            article.path,
            "bytes",
            len(article.content),
            flush=True,
        )
    if opts.check:
        ctx.pool.clear()
        ctx.broker.close()
        ctx.db.close()
        return
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_config=None, access_log=False)


if __name__ == "__main__":
    main()
