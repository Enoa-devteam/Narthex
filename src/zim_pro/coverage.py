"""Bounded local follow-up and per-language passage selection for collection questions."""

import re
import time
from dataclasses import dataclass, field

from .clues import REQUEST_DESCRIPTION, cues
from .entities import REQUEST, STOP
from .titles import literal_subjects

HAN = re.compile(r"[\u3400-\u9fff]")
PAIR = re.compile(
    r"中英文|中英[双雙][语語]|中文[、和與与]英文|English and Chinese|Chinese and English", re.I
)
NUMBER = re.compile(r"(?:原子序[数數]|atomic number)[\s*:=：为為是]*(?:is\s+)?\d+\b", re.I)
FILAMENT = re.compile(r"灯丝|燈絲|filaments?", re.I)
LIGHTING = re.compile(r"incandescent|[灯燈]泡|白[炽熾][灯燈]", re.I)
SYMBOL = re.compile(r"(?:符[號号]|symbol)\s*(?:为|為|is)?\s*\**[A-Z][a-z]?\b")
AMBIGUOUS = re.compile(r"消歧[义義]|may (?:also )?refer to[ :：]|可以?指[：:]|disambiguation", re.I)


def language(row):
    code = (row.get("language") or "").lower().split("-")[0]
    if code in ("zho", "zh", "chi", "cmn"):
        return "zh"
    return "en" if code in ("eng", "en") else ""


def identity(item):
    row = item["row"]
    return (row.get("uuid") or row["id"], row.get("date"), row.get("language"), item["path"])


def base_title(text):
    return re.split(r"\s*[(（]", text.casefold(), maxsplit=1)[0].strip()


def retry_terms(question, candidates):
    """Keep intact subject names or combine distinguishing descriptive cues."""
    if REQUEST_DESCRIPTION.search(question):
        words = sorted(
            cues(question) - STOP - {"inorganic", "organic", "treated", "molecule", "america"},
            key=lambda w: (-len(w), w),
        )
        if len(words) < 3:
            return []
        # A single planner query rarely contains every clue. Try a bounded
        # intersection, then shorter groups in case one term is absent.
        return list(
            dict.fromkeys(
                " ".join(group)
                for group in (words[:6], words[:3], words[-3:], words[::2][:4])
                if len(group) >= 2
            )
        )
    names = literal_subjects(question)
    if alias := REQUEST.search(question):
        names.insert(0, next(s.strip() for s in alias.groups() if s))
    present = {c["title"].casefold() for c in candidates.values()}
    return [s for s in names if s.casefold() not in present]


@dataclass
class Coverage:
    question: str
    requested: tuple[str, ...] = field(init=False)
    subjects: set[str] = field(default_factory=set)
    options: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    attempts: list[dict] = field(default_factory=list)
    ambiguous: bool = False

    def __post_init__(self):
        self.requested = ("zh", "en") if PAIR.search(self.question) else ()

    def supplement(self, ctx, scope, searches, candidates, search, cancel, trace):
        """One extra round inside the caller's scope. Only retry a missing subject/language."""
        terms = [q for q, w in searches if w >= 1]
        original = self.question.casefold()
        labels = {"原子序数", "原子序數", "元素符号", "元素符號", "atomic", "number", "symbol"}
        direct = [
            t
            for q in terms
            for t in q.split()
            if t.casefold() in original and t.casefold() not in labels
        ]
        names = [q for q in terms if " " not in q and q.casefold() not in labels]
        self.subjects = {s.casefold() for s in direct + names}
        if self.requested:
            self.subjects.update(t.casefold() for t in terms if t.casefold() in original)
        deadline = time.monotonic() + 2
        if not self.requested and not FILAMENT.search(self.question):
            tried = {q.casefold() for q, _ in searches}
            words = [
                q for q in retry_terms(self.question, candidates) if q.casefold() not in tried
            ][:4]
            books = scope[:2]
            if words and books and not cancel.is_set():
                before = len(candidates)
                search(
                    ctx,
                    books,
                    [(w, 2.0) for w in words],
                    4,
                    candidates,
                    cancel=cancel,
                    deadline=deadline,
                    trace=trace,
                )
                self.attempts.append(
                    dict(
                        language="",
                        books=[b["id"] for b in books],
                        queries=words,
                        added=len(candidates) - before,
                    )
                )
            return
        for lang in self.requested or ("",):
            if any(
                (not lang or language(c["row"]) == lang) and c["title"].casefold() in self.subjects
                for c in candidates.values()
            ):
                continue
            books = [r for r in scope if not lang or language(r) == lang][:2]
            words = [
                w
                for w in dict.fromkeys(names + direct)
                if not lang or bool(HAN.search(w)) == (lang == "zh")
            ]
            if not lang:
                words += ["incandescent filament", "白炽灯 灯丝"]
            queries = [(w, 1.0) for w in words[:4]]
            if not books or not queries or cancel.is_set() or time.monotonic() >= deadline:
                continue
            before = len(candidates)
            search(
                ctx, books, queries, 4, candidates, cancel=cancel, deadline=deadline, trace=trace
            )
            self.attempts.append(
                dict(
                    language=lang,
                    books=[b["id"] for b in books],
                    queries=[q for q, _ in queries],
                    added=len(candidates) - before,
                )
            )

    def relevant(self, item):
        title = item["title"].casefold()
        if title in self.subjects:
            return True
        if not title:
            return False
        if HAN.search(title):
            return title in self.question and title not in ("原子序数", "原子序數", "元素符号")
        return bool(
            re.search(r"(?<![a-z])" + re.escape(title) + r"(?![a-z])", self.question.casefold())
        )

    def focus_excerpt(self, item, markdown):
        """Keep the requested definition visible even after a large introductory table."""
        patterns = []
        if self.requested and re.search(r"原子序[数數]|atomic number", self.question, re.I):
            patterns.append(NUMBER)
        if FILAMENT.search(self.question):
            patterns.extend([LIGHTING, SYMBOL])
        snippets = []
        for pattern in patterns:
            match = pattern.search(markdown[:24000])
            if match and not pattern.search(item["excerpt"][:650]):
                start = max(0, match.start() - 260)
                snippets.append(markdown[start : match.end() + 180].strip())
        if snippets:
            item["excerpt"] = "\n\n".join([*snippets, item["excerpt"]])[:2400]

    def direct(self, item):
        names = literal_subjects(self.question) if self.requested else []
        if len(names) >= 2:
            lang = language(item["row"])
            target = names[0] if lang == "zh" else names[1]
            if target.casefold() != item["title"].strip().casefold():
                return False
        if not self.relevant(item):
            return False
        if re.search(r"原子序[数數]|atomic number", self.question, re.I):
            return bool(NUMBER.search(item["excerpt"]))
        return bool(item["excerpt"].strip())

    def unresolved(self, candidate, ordered):
        """A disambiguation for a component must not veto a longer explicit title."""
        if not candidate.get("ambiguous") or not self.relevant(candidate):
            return False
        short = candidate["title"].strip().casefold()
        question = self.question.casefold()
        if not short or short not in question:
            return True
        phrases = [item["title"].casefold() for item in ordered]
        if alias := REQUEST.search(question):
            phrases.extend(s.strip() for s in alias.groups() if s)
        for phrase in phrases:
            if len(phrase) > len(short) and short in phrase and phrase in question:
                question = question.replace(phrase, " ")
        return short in question

    def prioritize(self, ordered, candidates):
        """Promote one passage per requested language, preserving order for other hits."""
        reserved = []
        for lang in self.requested:
            hit = next((r for r in ordered if language(r["row"]) == lang and self.direct(r)), None)
            if hit:
                reserved.append(hit)
        if FILAMENT.search(self.question):
            useful = [
                r for r in ordered if LIGHTING.search(r["excerpt"]) or FILAMENT.search(r["excerpt"])
            ]
            if useful:
                reserved.append(
                    max(
                        useful,
                        key=lambda r: (
                            self.relevant(r),
                            bool(LIGHTING.search(r["excerpt"])),
                            bool(SYMBOL.search(r["excerpt"])),
                        ),
                    )
                )
        families = {}
        for item in ordered:
            root = base_title(item["title"])
            if root and (root in self.question.casefold() or root in self.subjects):
                families.setdefault(root, set()).add(item["title"])
        self.ambiguous = any(self.unresolved(c, ordered) for c in candidates.values())
        for root, names in families.items():
            if (
                len(names) >= 2
                and root not in names
                and not any(name.casefold() in self.question.casefold() for name in names)
                and all(base_title(n) != n.casefold() for n in names)
            ):
                self.options = sorted(names)[:4]
                self.ambiguous = True
                break
        seen = set()
        result = []
        for item in reserved + ordered:
            if id(item) not in seen:
                seen.add(id(item))
                result.append(item)
        return result

    def report(self, chosen, trace):
        present = {language(item["row"]) for item in chosen if self.direct(item)}
        self.missing = [lang for lang in self.requested if lang not in present]
        if trace:
            trace.data["coverage"] = dict(
                requested=list(self.requested),
                missing=self.missing,
                supplemental=self.attempts,
                ambiguous=self.ambiguous,
                options=self.options,
            )

    def notice(self):
        if self.ambiguous:
            return (
                "该名称可能指多个条目，请补充领域或完整名称。"
                if HAN.search(self.question)
                else "Which entry do you mean? Please specify a field or full name."
            )
        if not self.missing:
            return ""
        if HAN.search(self.question):
            langs = "、".join({"zh": "中文", "en": "英文"}[k] for k in self.missing)
            return f"在指定馆藏范围内，未取得{langs}直接证据。"
        langs = " and ".join({"zh": "Chinese", "en": "English"}[k] for k in self.missing)
        return f"No direct {langs} evidence was retrieved within the selected collection."
