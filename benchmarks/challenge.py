"""Check the ninth bank against the archives, including the separate challenge set."""

from libzim.reader import Archive

from zim_pro.fields import enrich
from zim_pro.library.reader import read_article

from .bank import protocol_for, verify_hash


def check_sources(directory, cases, extra):
    archives = {}
    for lang in ("zh", "en"):
        spec = protocol_for("acceptance412")["archives"][lang]
        path = directory / spec["file"]
        verify_hash(path, spec)
        archives[lang] = Archive(str(path))
    warnings = []
    for case in cases + extra:
        for lang, path in case["sources"]:
            if lang not in archives:
                continue
            article = read_article(archives[lang], path)
            if not article or article.path != path:
                raise ValueError((case["id"], path))
            item = {"excerpt": ""}
            enrich(item, article)
            records = item["records"]
            if case["category"] == "scopes":
                matches = {
                    (r["qualifier"], r["value"])
                    for r in records
                    if r["property"] == "area" and r["unit"] == case["unit"]
                }
                if matches != set(case["fields"].items()):
                    raise ValueError((case["id"], "invalid scope references"))
            for key, unit in case.get("units", {}).items():
                values = {
                    (r["value"], r["qualifier"])
                    for r in records
                    if r["property"] == key and r["unit"] == unit
                }
                if len(values) > 1:
                    warnings.append((case["id"], key, sorted(values)))
    if warnings:
        raise ValueError(f"Review multiple readings before replay: {warnings}")
    print("Scope checks complete. No competing parsed readings in the primary bank.")


def passed(case, row, book):
    verdict = row.get("verification", {})
    checks = {(x["n"], x["fragment"]) for x in row.get("citation_checks", []) if x["valid"]}
    pages = {
        s["n"]: s["path"] for s in row.get("trace", {}).get("sources", []) if s["book"] == book
    }
    ambiguity = case["category"] == "ambiguity"
    records = verdict.get("choices" if ambiguity else "claims", [])
    if (
        row.get("failure")
        or not records
        or any((c["n"], c["fragment_id"]) not in checks for c in records)
    ):
        return False
    if {pages.get(c["n"]) for c in records} != {p for _, p in case["sources"]}:
        return False
    if ambiguity:
        return bool(verdict.get("clarification") and not verdict.get("claims"))
    return verdict.get("status") == "supported" and {
        (c["qualifier"], c["value"], c["unit"], c["property"]) for c in records
    } == {(scope, value, case["unit"], "area") for scope, value in case["fields"].items()}


def main():
    import argparse
    import asyncio
    import json
    from pathlib import Path

    from zim_pro.config import Config
    from zim_pro.evaluate import execute

    from .bank import challenges

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    cases = challenges()
    check_sources(args.directory, [], cases)
    books = {k: s["book"] for k, s in protocol_for("acceptance412")["archives"].items()}
    cfg = Config(
        _env_file=None,
        offline=True,
        data_dir=args.directory.resolve(),
        admin_token=None,
        redis_url=None,
    )
    rows = asyncio.run(execute(cases, books, cfg, "real", False, True, True))
    flags = {
        c["id"]: [passed(c, r, books["en"]) for r in rows if r["id"] == c["id"]] for c in cases
    }
    if any(len(group) != 3 for group in flags.values()):
        raise ValueError("Incomplete challenge")
    with args.output.open("x", encoding="utf8") as f:
        json.dump(dict(revision=args.revision, trials=rows, passes=flags), f, ensure_ascii=False)
    print(flags)


if __name__ == "__main__":
    main()
