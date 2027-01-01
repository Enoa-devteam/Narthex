"""Immutable, versioned evidence attached to one answer, independent of UI numbering."""

import hashlib
import json
from pathlib import Path

from .library.scanner import read_book
from .trace import SECRET


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def snapshot(source, secret=None):
    sent = source.sent
    edition = source.edition
    if not sent or not edition.get("uuid") or source.kind != "library":
        return None
    identity = {**edition, "path": source.path}
    page = digest(identity)
    parts = []

    def add(quote, locator):
        safe = SECRET.sub("[redacted]", quote.replace(secret, "[redacted]") if secret else quote)
        parts.append(
            dict(
                fragment_id=digest([page, locator, quote]),
                locator=locator,
                quote=safe,
                redacted=safe != quote,
            )
        )

    for record in getattr(source, "records", []):
        if record["quote"] in sent:
            add(record["quote"], record["locator"])
        if len(parts) >= 12:
            break
    # Preserve a bounded extract even when a field parser cannot locate the passage.
    add(sent[:600], dict(kind="article", offset=0))
    return dict(
        n=source.n,
        source_id=page,
        identity=identity,
        fragments=parts,
        input_sha256=hashlib.sha256(sent.encode()).hexdigest(),
    )


def save(db, message_id, sources, secret):
    payload = [s for source in sources if (s := snapshot(source, secret))]
    db.execute(
        "INSERT INTO answer_evidence(message_id,payload) VALUES (?,?)",
        (message_id, json.dumps(payload, ensure_ascii=False)),
    )


def resolve(db, entry, cache):
    """Never substitute a newer book with the same logical id for the cited edition."""
    ident = entry["identity"]
    key = (ident["uuid"], ident["date"], ident["language"])
    if key not in cache:
        cache[key] = None
        rows = db.all(
            "SELECT id,path FROM books WHERE uuid=? AND date=? AND language=? AND error IS NULL",
            key,
        )
        for row in rows:
            try:
                actual = read_book(Path(row["path"]))
            except (OSError, ValueError, RuntimeError):
                continue
            if tuple(actual.get(k) for k in ("uuid", "date", "language")) == key:
                cache[key] = row["id"]
                break
    return cache[key]


def restore(db, rows, cache, message):
    """Enrich history only. A pre-migration answer has no verifiable edition."""
    if message["role"] != "assistant":
        return
    entries = json.loads(rows) if rows else []
    by_number = {s["n"]: s for s in entries}
    message["evidence"] = entries
    message["evidence_status"] = "recorded" if entries else "unverified"
    for src in message.get("sources", []):
        if not isinstance(src, dict) or src.get("kind") == "web":
            continue
        record = by_number.get(src.get("n"))
        book = resolve(db, record, cache) if record else None
        if book:
            src.update(
                book=book,
                path=record["identity"]["path"],
                edition_status="original",
                source_id=record["source_id"],
            )
        else:
            src.update(
                edition_status="archived" if record else "unverified",
                book="",
                path="",
                media=[],
                original="",
            )
            if record:
                src["excerpt"] = record["fragments"][-1]["quote"]
