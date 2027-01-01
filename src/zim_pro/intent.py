"""Keep the user's constraints separate from the planner's search suggestions."""

import re
from dataclasses import asdict, dataclass

from .library.reader import resolve_redirects

# Curated lookup seeds, not facts. Never infer an entity from a bare Latin symbol.
NAMES = (
    ("钨", "鎢", "Tungsten", "Wolfram"),
    ("铝", "鋁", "Aluminium", "Aluminum"),
    ("硅", "矽", "Silicon"),
    ("锂", "鋰", "Lithium"),
    ("钛", "鈦", "Titanium"),
    ("铀", "鈾", "Uranium"),
    ("钠", "鈉", "Sodium"),
    ("铂", "鉑", "Platinum"),
)
FIELDS = {
    "symbol": r"(?:元素|化[学學])?符[号號]|\bsymbol\b",
    "atomic_number": r"原子序[数數]|\batomic number\b",
    "name": r"哪[种種个個]|叫什[么麼]|名[稱称]|英文名|中文名|what (?:is it called|element)",
    "melting_point": r"熔[点點]|melting point",
    "date": r"日期|哪一天|\bdate\b",
}
LANGS = {"eng": "en", "en": "en", "zho": "zh", "chi": "zh", "zh": "zh", "cmn": "zh"}


def language_codes(row):
    codes = re.split(r"[,;\s]+", (row.get("language") or "").lower())
    return {LANGS.get(code.split("-")[0], code) for code in codes if code}


def matches(text):
    for group in NAMES:
        for word in group:
            pattern = rf"(?<![a-z]){word}(?![a-z])" if word.isascii() else word
            if re.search(pattern, text, re.I):
                yield word, group
                break


@dataclass
class Intent:
    original: str
    question_language: str
    answer_language: str
    search_languages: list[str]
    fields: list[str]
    books: list[str]

    def needs_search(self):
        return bool(
            self.search_languages
            or self.fields
            or "馆藏" in self.original
            or next(matches(self.original), None)
        )

    def restrict(self, rows):
        if not self.search_languages:
            return rows
        allowed = set(self.search_languages)
        return [r for r in rows if language_codes(r) and language_codes(r) <= allowed]

    def enrich(self, ctx, focus, plan, trace):
        """Look up redirects only in the scoped focus. Bound both I/O and query fan-out."""
        user = list(matches(self.original))
        quoted = re.findall(r'[“「《"]([^”」》"\n]{1,64})[”」》"]', self.original)
        suggested = [] if user else list(matches(" ".join(plan.queries)))
        seeds = [*quoted, *(word for word, _ in user)]
        if not seeds and re.fullmatch(r"[\w-]{1,40}", self.original):
            seeds.append(self.original)
        redirects = []
        for row in focus[:8] if seeds else []:
            try:
                archive = ctx.pool.get(row["path"])
                for seed in seeds[:4]:
                    if not archive.has_entry_by_title(seed):
                        continue
                    entry = archive.get_entry_by_title(seed)
                    if entry.is_redirect and (target := resolve_redirects(entry)):
                        redirects.append(dict(book=row["id"], alias=seed, title=target.title))
            except (OSError, RuntimeError, KeyError):
                continue  # the search itself reports unreadable books
        local = [r["title"] for r in redirects]
        groups = [*user, *matches(" ".join(local))]
        aliases = [s for _, names in (groups or suggested) for s in names]
        plan.aliases = list(dict.fromkeys([*local, *seeds, *aliases]))[:10]
        if trace:
            trace.data["intent"] = dict(
                **asdict(self),
                redirects=redirects,
                entities=[name for name, _ in groups],
                unverified_suggestions=[name for name, _ in suggested],
                aliases=plan.aliases,
                effective_languages=sorted({code for row in focus for code in language_codes(row)}),
            )


def analyse(question, rows):
    language = "zh" if re.search(r"[\u3400-\u9fff]", question) else "en"
    answer = language
    search = []
    both = re.search(
        r"中英文|中英双语|中英雙語|中文和英文|中文[、與与]英文"
        r"|Chinese and English|English and Chinese",
        question,
        re.I,
    )
    for code, name, english in (("zh", "中文", "Chinese"), ("en", "英文", "English")):
        reply = rf"{name}(?:[简簡]短)?(?:回答|回复|回覆|作答)|(?:answer|reply) in {english}"
        if re.search(reply, question, re.I):
            answer = code
        source = (
            rf"{name}(?:版)?的?(?:[资資]料|[来來]源|[书書]?[库庫]|[馆館]藏|文献|文獻|[条條]目)"
            rf"|{english} (?:sources|books|references|archives)"
        )
        if re.search(source, question, re.I):
            search.append(code)
    if both:
        search = ["zh", "en"]
    fields = [k for k, pattern in FIELDS.items() if re.search(pattern, question, re.I)]
    return Intent(question, language, answer, search, fields, [r["id"] for r in rows])
