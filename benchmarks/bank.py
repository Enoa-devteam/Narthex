"""Validate the frozen split, optionally read back every positive reference."""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
PROTOCOL = json.loads((ROOT / "protocol.json").read_text(encoding="utf8"))
COUNTS = dict(direct=30, alias=15, fuzzy=15, bilingual=15, multi=10, absent=10, conflict=5)


def load(name):
    return [
        json.loads(line)
        for line in (ROOT / f"{name}.jsonl").read_text(encoding="utf8").splitlines()
    ]


def norm(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


def validate(regression, acceptance):
    if Counter(x["category"] for x in acceptance) != COUNTS:
        raise ValueError("Expected 100 questions with frozen category counts")
    if Counter(x["id"] for x in regression) != Counter(PROTOCOL["failure_conditions"].keys()):
        raise ValueError("Invalid seven-question regression set")
    dev = {norm(x["entity"]) for x in regression}
    holdout = {norm(x["entity"]) for x in acceptance}
    references = {tuple(ref) for x in regression for ref in x["sources"]}
    if (
        dev & holdout
        or len(holdout) != 100
        or any(tuple(ref) in references for x in acceptance for ref in x["sources"])
    ):
        raise ValueError("Entity or source leakage")
    rows = regression + acceptance
    for key in ("id", "question"):
        if len({norm(x[key]) for x in rows}) != len(rows):
            raise ValueError(f"Duplicate {key}")
    for x in rows:
        refs = {ref[0] for ref in x["sources"]}
        if not x["scope"] or not refs <= set(x["scope"]) <= PROTOCOL["archives"].keys():
            raise ValueError(x["id"])
        if x["answerable"] != (x["category"] not in ("absent", "conflict")):
            raise ValueError(x["id"])
        if x["category"] == "bilingual" and refs != {"zh", "en"}:
            raise ValueError(x["id"])
        if x["category"] == "absent":
            if x["sources"] or x["fields"]:
                raise ValueError(x["id"])
        elif not x["sources"] or not x["fields"] or not all(x["fields"].values()):
            raise ValueError(x["id"])


FROZEN45 = "6fa0dbb232c729d6e1ac6239441198e929bbbb0f6a1f35db8c2f6b6b2334f2e7"


FROZEN46 = "b19d743176d73959685a4637146fa2ee6972446acc9a0c8ce5ec0a64cfad76cf"


def validate45(cases, conflicts):
    _validate_frozen(cases, conflicts, load("acceptance"), FROZEN45)


def validate46(cases, conflicts):
    _validate_frozen(cases, conflicts, load("acceptance") + load("acceptance45"), FROZEN46)


FROZEN47 = "141ab92fcc4891df992e411d82816de65480e47554d9aef086faa59e92ecb2e2"


def validate47(cases, conflicts):
    old = load("acceptance") + load("acceptance45") + load("acceptance46")
    _validate_frozen(cases, conflicts, old, FROZEN47)


FROZEN48 = "62110083ec31b4e1678b4d44175ec095a6b2238294da62484ec39d6b5c736c12"
PROTOCOL48 = "ff0241f472bd523f5c2e6f5b8789c2387dca5f8d7a7c8c88173afe2e8f4b4e1a"


FROZEN49 = "3c7f19819a13b65bc5db048c274c189666679e04209c7dd245afdee486d9f84f"
PROTOCOL49 = "e87bcc66ca03630105c7c190da0a6b0b064550d4b5a433f6496bfc92beb41577"


FROZEN410 = "599863fa1bdc28681baa5004b88fceb97916ac09210cad621adbadb43948a083"
PROTOCOL410 = "e03a588bf302399dff0a057e11637a0eb3754c1cfb8ebf3aafaf0c6d60a56213"


def validate410(cases, conflicts):
    protocol_for("acceptance410")
    old = [c for suffix in ("", "45", "46", "47", "48", "49") for c in load("acceptance" + suffix)]
    _validate_frozen(cases, conflicts, old, FROZEN410)


FROZEN411 = "fd19cdace7346d0b3885143015ecad8256850c7e0ac69974a4f6fe2160e64427"
PROTOCOL411 = "c726c8c65f4c70aa4b87af118f7909e86e8901aeb47387b3b90439bdd8aed360"


def validate411(cases, conflicts):
    protocol_for("acceptance411")
    old = [
        c
        for suffix in ("", "45", "46", "47", "48", "49", "410")
        for c in load("acceptance" + suffix)
    ]
    _validate_frozen(cases, conflicts, old, FROZEN411)


FROZEN412 = "e48a0a812700d9819524aceec2349de38734c2caba042499f2140d7f7091b623"
PROTOCOL412 = "da95614cf37a565ade5627a05a491cae38dc9e909dfc64a67a9de5e73deb8969"


def validate412(cases, conflicts):
    protocol_for("acceptance412")
    old = [
        c
        for suffix in ("", "45", "46", "47", "48", "49", "410", "411")
        for c in load("acceptance" + suffix)
    ]
    _validate_frozen(cases, conflicts, old, FROZEN412)


def challenges():
    rows = load("challenge412")
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    if digest != "5d1e1145f06fc22b12f989a2bdc81db2cd39c51f24186d96c762345012cd64ea":
        raise ValueError("Challenge references changed")
    return rows


def validate49(cases, conflicts):
    protocol_for("acceptance49")
    old = [c for suffix in ("", "45", "46", "47", "48") for c in load("acceptance" + suffix)]
    _validate_frozen(cases, conflicts, old, FROZEN49)


def protocol_for(suite):
    digests = {
        "acceptance48": PROTOCOL48,
        "acceptance49": PROTOCOL49,
        "acceptance410": PROTOCOL410,
        "acceptance411": PROTOCOL411,
        "acceptance412": PROTOCOL412,
    }
    if suite not in digests:
        return PROTOCOL
    expected = digests[suite]
    spec = json.loads(
        (ROOT / f"protocol{suite.removeprefix('acceptance')}.json").read_text(encoding="utf8")
    )
    if hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError("Geographic protocol changed")
    return spec


def validate48(cases, conflicts):
    protocol_for("acceptance48")
    old = [c for suffix in ("", "45", "46", "47") for c in load("acceptance" + suffix)]
    _validate_frozen(cases, conflicts, old, FROZEN48)


def verify_hash(path, spec):
    if "sha256" in spec:
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != spec["sha256"]:
                raise ValueError("Archive digest mismatch")


def replay_conflicts(suite, cases):
    if suite == "acceptance":
        validate(load("regression"), cases)
        return load("conflicts")
    source, check = {
        "acceptance45": ("conflicts45", validate45),
        "acceptance46": ("conflicts46", validate46),
        "acceptance48": ("conflicts48", validate48),
        "acceptance49": ("conflicts49", validate49),
        "acceptance410": ("conflicts410", validate410),
        "acceptance411": ("conflicts411", validate411),
        "acceptance412": ("conflicts412", validate412),
        "acceptance47": ("conflicts47", validate47),
    }[suite]
    ledger = load(source)
    check(cases, ledger)
    return ledger


def _validate_frozen(cases, conflicts, old, fingerprint):
    validate(load("regression"), cases)
    entities = {norm(row["entity"]) for row in old}
    questions = {norm(row["question"]) for row in old}
    references = {tuple(ref) for row in old for ref in row["sources"]}
    for row in cases:
        if (
            norm(row["entity"]) in entities
            or norm(row["question"]) in questions
            or any(tuple(ref) in references for ref in row["sources"])
        ):
            raise ValueError("Overlap with development cases")
    material = json.dumps([cases, conflicts], sort_keys=True).encode()
    if hashlib.sha256(material).hexdigest() != fingerprint:
        raise ValueError("Independent replay bank changed")


def make_conflicts(directory, rows=None):
    from zim_pro.builder.writer import Stage, ZimMeta, write_zim

    spec = PROTOCOL["archives"]["synthetic"]
    target = directory / spec["file"]
    if target.exists():
        raise FileExistsError(target)
    with TemporaryDirectory() as tmp:
        stage = Stage(Path(tmp))
        rows = load("conflicts") if rows is None else rows
        for row in rows:
            text = row["text"]
            stage.add_page(
                row["path"],
                text.split("。")[0] + row["path"],
                f"<html><body><p>{text}</p></body></html>",
                text,
            )
        stage.main = rows[0]["path"]
        write_zim(
            stage, ZimMeta(spec["book"], "模拟台账", language="zho", date=spec["date"]), target
        )
    return target


def verify(directory, *, geography=False):
    from libzim.reader import Archive

    from zim_pro.library.reader import html_to_text, read_article

    archives = {}
    for key in ("zh", "en"):
        spec = protocol_for("acceptance48" if geography else "acceptance")["archives"][key]
        verify_hash(directory / spec["file"], spec)
        a = Archive(str(directory / spec["file"]))
        if str(a.uuid) != spec["uuid"] or a.get_metadata("Date").decode() != spec["date"]:
            raise ValueError(f"Wrong snapshot: {key}")
        archives[key] = a
    conflicts = {
        r["path"]: r["text"]
        for r in load("conflicts")
        + load("conflicts45")
        + load("conflicts46")
        + load("conflicts47")
        + load("conflicts48")
        + load("conflicts49")
        + load("conflicts410")
        + load("conflicts411")
        + load("conflicts412")
    }
    for row in (
        load("acceptance48")
        + load("acceptance49")
        + load("acceptance410")
        + load("acceptance411")
        + load("acceptance412")
        if geography
        else (
            load("acceptance")
            + load("acceptance45")
            + load("acceptance46")
            + load("acceptance47")
            + load("regression")
        )
    ):
        for lang, path in row["sources"]:
            if lang == "synthetic":
                if row["fields"][path[-1]] not in conflicts[path]:
                    raise ValueError(path)
                continue
            article = read_article(archives[lang], path)
            if not article or article.path != path:
                raise ValueError(path)
            text = html_to_text(article.content)
            for key in ("alias", "condition", "unit", "registry"):
                if row.get(key) and norm(row[key]) not in norm(text):
                    raise ValueError((row["id"], path, key))
            for key, value in row["fields"].items():
                if key == "name" and value == "钨" and lang == "en":
                    value = "Tungsten"
                if key in row.get("units", {}):
                    unit = row["units"][key]
                    pattern = {
                        "m": r"(?:米|m)",
                        "ft": r"(?:英尺|ft)",
                        "km²": r"(?:平方公里|km\s*2)",
                    }[unit]
                    literal = re.escape(value)
                    if "–" in value and row["id"].startswith("H"):
                        low, high = map(re.escape, value.split("–"))
                        literal = low + r"\s*" + pattern + r"(?:\s*\([^()]{1,35}\))?\s+to\s+" + high
                    present = re.search(
                        r"(?<![\d,.])" + literal + r"\s*" + pattern + r"(?![a-zA-Z0-9])",
                        unicodedata.normalize("NFKC", text),
                    )
                elif key == "number" or key == "neutrons":
                    present = re.search(r"(?<![0-9])" + value + r"(?![0-9])", text)
                elif key == "symbol":
                    present = re.search(r"(?<![A-Za-z])" + value + r"(?![A-Za-z])", text)
                else:
                    present = norm(value) in norm(text)
                if not present:
                    raise ValueError((row["id"], path, key, value))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--geography", type=Path)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--build-conflicts", type=Path)
    args = parser.parse_args()
    validate(load("regression"), load("acceptance"))
    validate45(load("acceptance45"), load("conflicts45"))
    validate46(load("acceptance46"), load("conflicts46"))
    validate47(load("acceptance47"), load("conflicts47"))
    validate48(load("acceptance48"), load("conflicts48"))
    validate49(load("acceptance49"), load("conflicts49"))
    validate410(load("acceptance410"), load("conflicts410"))
    validate411(load("acceptance411"), load("conflicts411"))
    validate412(load("acceptance412"), load("conflicts412"))
    challenges()
    if args.geography:
        verify(args.geography, geography=True)
        print("Geography references and units verified")
    print("Seven regression and nine 100-case banks validated")
    if args.data:
        verify(args.data)
        print("All positive references resolved with matching fields")
    if args.build_conflicts:
        print(make_conflicts(args.build_conflicts))
