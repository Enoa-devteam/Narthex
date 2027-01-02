"""Opt-in CPU embeddings. Never fetch a tokenizer, model or index at runtime."""

import argparse
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

MODEL = "model_qint8_avx512_vnni.onnx"
WEIGHTS = "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88"
TOKENIZER = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
VERSION = "e5-small-v2-48"
DIM = 384


class Encoder:
    def __init__(self, directory, threads):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, expected in [(MODEL, WEIGHTS), ("tokenizer.json", TOKENIZER)]:
            with (directory / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Wrong encoder file")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=48)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(directory / MODEL), options, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        import numpy as np

        tokens = self.tokenizer.encode_batch(texts)
        ids = np.array([item.ids for item in tokens], dtype=np.int64)
        mask = np.array([item.attention_mask for item in tokens], dtype=np.int64)
        hidden = self.session.run(
            None, dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids))
        )[0]
        pooled = (hidden * mask[:, :, None].astype("float32")).sum(axis=1)
        norm = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(norm).all() or (norm <= 0).any():
            raise ValueError("Invalid embedding")
        return pooled / norm


def entries(archive):
    from selectolax.lexbor import LexborHTMLParser

    for i in range(archive.all_entry_count):
        entry = archive._get_entry_by_id(i)
        if entry.is_redirect:
            continue
        item = entry.get_item()
        if not item.mimetype.startswith("text/html") or not entry.title:
            continue
        if entry.title.casefold().startswith(
            ("category:", "分类:", "分類:", "template:", "模板:", "file:", "文件:", "檔案:")
        ):
            continue
        tree = LexborHTMLParser(bytes(item.content))
        if any(
            (m.attributes.get("http-equiv") or "").strip().casefold() == "refresh"
            for m in tree.css("meta[http-equiv]")
        ):
            continue
        lead = ""
        for p in tree.css("p")[:8]:
            text = " ".join(p.text(separator=" ", strip=True).split())
            if len(text) >= 24:
                lead = text[:460]
                break
        if not lead:
            continue
        yield entry.path, entry.title, "passage: " + entry.title[:120] + " " + lead


def build(path, directory, encoder):
    import numpy as np
    from libzim.reader import Archive

    archive = Archive(str(path.resolve()))
    identity = str(archive.uuid)
    names = []
    vectors = []
    batch = []

    def flush():
        if batch:
            vectors.append(encoder.encode(batch))
            batch.clear()

    for key, title, lead in entries(archive):
        names.append([key, title])
        batch.append(lead)
        if len(batch) == 48:
            flush()
            if len(names) % 2400 == 0:
                print(identity, len(names), flush=True)
    flush()
    if not names:
        raise ValueError("No HTML entries")
    metadata = dict(uuid=identity, encoder=WEIGHTS, version=VERSION, pages=names)
    target = directory / (identity + ".npz")
    with TemporaryDirectory(dir=directory) as tmp:
        out = Path(tmp) / target.name
        np.savez(
            out,
            meta=np.frombuffer(json.dumps(metadata, ensure_ascii=False).encode(), dtype="uint8"),
            matrix=np.concatenate(vectors),
        )
        out.replace(target)
    print("Built", target, len(names), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("archives", type=Path, nargs="+")
    parser.add_argument("--threads", type=int, choices=range(1, 33), default=4)
    args = parser.parse_args()
    encoder = Encoder(args.directory, args.threads)
    for path in args.archives:
        build(path, args.directory, encoder)


@lru_cache(maxsize=1)
def query_encoder(directory):
    return Encoder(directory, 2)


@lru_cache(maxsize=2)
def load_index(path, stamp, identity):
    import numpy as np

    with np.load(path, allow_pickle=False) as data:
        meta = json.loads(data["meta"].tobytes())
        matrix = data["matrix"]
    if (
        meta["uuid"] != identity
        or meta["encoder"] != WEIGHTS
        or meta["version"] != VERSION
        or matrix.dtype != np.float32
        or matrix.shape != (len(meta["pages"]), DIM)
        or not np.isfinite(matrix).all()
    ):
        raise ValueError("Incompatible index")
    return matrix, meta["pages"]


def nearest(directory, rows, question, cancel):
    import numpy as np

    q = None
    results = []
    for row in rows[:8]:
        if cancel and cancel.is_set():
            break
        identity = str(row.get("uuid", ""))
        if not re.fullmatch("[a-fA-F0-9-]{32,36}", identity):
            continue
        path = directory / (identity + ".npz")
        try:
            stamp = path.stat()
            if q is None:
                q = query_encoder(directory).encode(["query: " + question[:600]])[0]
            mat, pages = load_index(path, (stamp.st_mtime_ns, stamp.st_size), identity)
            scores = np.einsum("ij,j->i", mat, q)
            ranked = []
            for i in np.argsort(-scores, kind="stable")[:8]:
                key, title = pages[i]
                if not isinstance(key, str) or not isinstance(title, str):
                    raise ValueError("Invalid page")
                ranked.append((key, title, float(scores[i])))
            results.append((row, "ok", ranked))
        except FileNotFoundError:
            results.append((row, "missing", []))
        except Exception:
            results.append((row, "unavailable", []))
    return results


def route(rows, question, candidates, policy):
    """Bypass encoding only on literal, unambiguous native hits in every focused book."""
    from .clues import REQUEST_DESCRIPTION
    from .titles import literal_subjects, probes

    if policy == "off":
        return False, "disabled"
    if policy == "always":
        return True, "configured"
    if REQUEST_DESCRIPTION.search(question) or re.search(
        r"known as|called|别称|別稱|别名|別名", question, re.I
    ):
        return True, "description"
    names = {
        name.casefold()
        for name in (literal_subjects(question) or probes(question, []))
        if len(name) > 1
    }
    if not names or not rows:
        return True, "no_literal"
    covered = set()
    for row in rows:
        matched = set()
        for (book, path), entry in candidates.items():
            if book != row["id"]:
                continue
            found = {name.casefold() for name in entry.get("exact", [])} & names
            if found:
                matched.add(path)
                covered.update(found)
        if len(matched) != 1:
            return True, "ambiguous_or_missing"
    if not names <= covered:
        return True, "partial"
    return False, "literal_coverage"


async def supplement(directory, rows, question, candidates, trace, cancel, policy="always"):
    import asyncio
    import time

    from .retrieval import RRF_K

    if not directory or (cancel and cancel.is_set()):
        return
    started = time.monotonic()
    enabled, reason = route(rows, question, candidates, policy)
    audit = dict(
        encoder=WEIGHTS, version=VERSION, books=[], policy=policy, reason=reason, attempted=enabled
    )
    if not enabled:
        if trace:
            audit["ms"] = round(1000 * (time.monotonic() - started), 2)
            trace.data["vectors"] = audit
        return
    try:
        found = await asyncio.wait_for(
            asyncio.to_thread(nearest, directory, rows, question, cancel), timeout=6
        )
    except TimeoutError:
        audit["fallback"] = "timeout"
    except (ImportError, OSError, RuntimeError):
        audit["fallback"] = "unavailable"
    else:
        if cancel and cancel.is_set():
            return
        for row, status, hits in found:
            audit["books"].append(
                dict(
                    book=row["id"],
                    state=status,
                    hits=[dict(path=k, score=round(s, 5)) for k, _, s in hits],
                )
            )
            if hits and trace:
                trace.search(row["id"], question, question, 2.0, "semantic", len(hits))
            for rank, (path, title, _similarity) in enumerate(hits):
                entry = candidates.setdefault(
                    (row["id"], path),
                    dict(row=row, path=path, title=title, score=0.0, found_by=set()),
                )
                entry["score"] += 2.0 / (RRF_K + rank)
                entry["found_by"].add("semantic")
    audit["ms"] = round(1000 * (time.monotonic() - started), 2)
    if trace:
        trace.data["vectors"] = audit


if __name__ == "__main__":
    main()
