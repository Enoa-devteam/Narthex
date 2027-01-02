"""Check ambiguous clues against canonical English lead paragraphs, before replay."""

import re
from collections import defaultdict

from zim_pro.fields import text
from zim_pro.library.reader import clean_tree


def audit(cases, leads):
    keys = {
        c["id"]: [s.casefold() for s in (c.get("anchors") or [c.get("alias")])]
        for c in cases
        if c["category"] in ("alias", "fuzzy")
    }
    aliases = {
        c["id"]: re.compile(
            r"\b(?:called|known as) (?:the )?" + re.escape(c["alias"].casefold()) + r"(?!\w)"
        )
        for c in cases
        if c.get("alias")
    }
    hits = defaultdict(set)
    for path, lead in leads:
        plain = lead.casefold()
        for i, words in keys.items():
            if all(s in plain for s in words):
                if i not in aliases or aliases[i].search(plain):
                    hits[i].add(path)
    return {
        c["id"]: sorted(hits[c["id"]])
        for c in cases
        if c["id"] in keys and hits[c["id"]] != {c["sources"][0][1]}
    }


def leads(archive, cases):
    # Cheap literal prefilter on uncompressed HTML before parsing the candidate leads.
    tokens = {
        max(re.findall("[A-Za-z]+", a), key=len).lower().encode()
        for c in cases
        for a in (c.get("anchors") or [c.get("alias")])[:1]
        if a
    }
    for index in range(archive.entry_count):
        entry = archive._get_entry_by_id(index)
        if entry.is_redirect:
            continue
        item = entry.get_item()
        if not item.mimetype.startswith("text/html"):
            continue
        html = bytes(item.content)
        raw = html.lower()
        if not any(t in raw for t in tokens):
            continue
        for p in clean_tree(html).css("p")[:4]:
            lead = text(p)[:480]
            if lead:
                yield entry.path, lead


def main():
    import argparse
    from pathlib import Path

    from libzim.reader import Archive

    from .bank import load, protocol_for, replay_conflicts, verify_hash

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    suite = "acceptance411"
    cases = load(suite)
    replay_conflicts(suite, cases)
    spec = protocol_for(suite)["archives"]["en"]
    path = args.directory / spec["file"]
    verify_hash(path, spec)
    failures = audit(cases, leads(Archive(str(path)), cases))
    if failures:
        raise ValueError(f"Review ambiguous or missing clues before replay: {failures}")
    print("Unique lead matches for all 30 alias and description cases")


if __name__ == "__main__":
    main()
