"""Build local, edition-scoped title hints. These are never answer evidence."""

import argparse
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .library.reader import resolve_redirects

ENGLISH = re.compile(
    r"英[语語文](?:名[称稱]?)?\s*[:：]\s*"
    r"([A-Z][A-Za-zÀ-ÿ'’ .–-]{1,78}?)(?=\s*[,;；，。)、（(）/]|$)"
)
SCHEMA = """CREATE TABLE hints (
    target TEXT NOT NULL, alias TEXT NOT NULL, title TEXT NOT NULL,
    source TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
    PRIMARY KEY(target,alias,title,source,path)) WITHOUT ROWID"""


def key(text):
    return " ".join(text.replace("_", " ").casefold().split())


def translated(title, html):
    from selectolax.lexbor import LexborHTMLParser

    for p in LexborHTMLParser(html).css("p")[:4]:
        text = " ".join(p.text(separator=" ", strip=True).split())
        if text.startswith(title) and (m := ENGLISH.search(text[:240])):
            return m[1].strip()


def populate(db, zh, en):
    db.execute(SCHEMA)

    def add(target, alias, title, source, path, kind):
        if 1 < len(alias) <= 80 and 1 < len(title) <= 80 and key(alias) != key(title):
            db.execute(
                "INSERT OR IGNORE INTO hints VALUES (?,?,?,?,?,?)",
                (str(target.uuid), key(alias), title, str(source.uuid), path, kind),
            )

    for archive in (zh, en):
        for i in range(archive.all_entry_count):
            entry = archive._get_entry_by_id(i)
            if entry.is_redirect:
                if dest := resolve_redirects(entry):
                    add(archive, entry.title, dest.title, archive, entry.path, "redirect")
                continue
            if archive is not zh:
                continue
            item = entry.get_item()
            if not item.mimetype.startswith("text/html"):
                continue
            name = translated(entry.title, bytes(item.content))
            if not name or not en.has_entry_by_title(name):
                continue
            target = resolve_redirects(en.get_entry_by_title(name))
            if target and target.get_item().mimetype.startswith("text/html"):
                add(en, entry.title, target.title, zh, entry.path, "english_name")
                add(zh, target.title, entry.title, zh, entry.path, "english_name")
                add(zh, name, entry.title, zh, entry.path, "english_name")
    db.commit()


def phrases(question):
    terms = {}
    for m in re.finditer(
        r"[一-龥]+|[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’.–-]*(?: +[A-Za-zÀ-ÿ'’.–-]+)*", question[:400]
    ):
        phrase = m[0].strip(".")
        han = bool(re.match("[一-龥]", phrase))
        tokens = list(phrase) if han else phrase.split()
        for count in range(min(len(tokens), 12 if han else 6), 1 if han else 0, -1):
            for i in range(len(tokens) - count + 1):
                s = ("" if han else " ").join(tokens[i : i + count])
                if len(s) >= (2 if han else 4):
                    terms.setdefault(key(s), s)
                if len(terms) >= 512:
                    return terms
    return terms


def lookup(path, question, focus):
    if not path:
        return []
    terms = phrases(question)
    if not terms:
        return []
    records = []
    try:
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            for row in focus[:8]:
                if not row.get("uuid"):
                    continue
                query = (
                    "SELECT * FROM hints WHERE target=? AND alias IN ("
                    + ",".join("?" for _ in terms)
                    + ") LIMIT 129"
                )
                rows = db.execute(query, (str(row["uuid"]), *terms)).fetchall()
                if len(rows) > 128:
                    continue
                seen = []
                for alias in sorted({r["alias"] for r in rows}, key=lambda a: (-len(a), a)):
                    if any(alias in term for term in seen):
                        continue
                    seen.append(alias)
                    group = [r for r in rows if r["alias"] == alias]
                    if len({r["title"] for r in group}) != 1:
                        continue
                    r = group[0]
                    if r["title"] and len(r["title"]) <= 80:
                        records.append(
                            dict(
                                book=row["id"],
                                alias=terms[alias],
                                title=r["title"],
                                source=r["source"],
                                path=r["path"],
                                kind=r["kind"],
                            )
                        )
    except (OSError, sqlite3.Error, KeyError, IndexError, TypeError):
        return []
    return records[:4]


def main():
    from libzim.reader import Archive

    parser = argparse.ArgumentParser()
    for name in ["zh", "en", "output"]:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        out = Path(tmp) / "alignment.db"
        with closing(sqlite3.connect(out)) as db:
            populate(db, Archive(str(args.zh)), Archive(str(args.en)))
            print(db.execute("SELECT kind,count(*) FROM hints GROUP BY kind").fetchall())
        out.replace(args.output)


if __name__ == "__main__":
    main()
