"""Keep the user's constraints separate from the planner's search suggestions."""

import re
from dataclasses import asdict, dataclass

from .alignment import lookup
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
    ("金", "金", "Gold", "Aurum"),
    ("银", "銀", "Silver", "Argentum"),
    ("铜", "銅", "Copper", "Cuprum"),
    ("铁", "鐵", "Iron", "Ferrum"),
    ("汞", "汞", "Mercury", "水银", "水銀", "Hydrargyrum"),
    ("钾", "鉀", "Potassium", "Kalium"),
    ("铅", "鉛", "Lead", "Plumbum"),
    ("锡", "錫", "Tin", "Stannum"),
    ("锑", "銻", "Antimony", "Stibium"),
    ("硫", "硫", "Sulfur", "Sulphur"),
    ("铯", "銫", "Caesium", "Cesium"),
    ("铍", "鈹", "Beryllium"),
    ("硼", "硼", "Boron"),
    ("碳", "碳", "Carbon"),
    ("氢", "氫", "Hydrogen"),
    ("氦", "氦", "Helium"),
    ("氮", "氮", "Nitrogen"),
    ("氧", "氧", "Oxygen"),
    ("氟", "氟", "Fluorine"),
    ("氖", "氖", "Neon"),
    ("镁", "鎂", "Magnesium"),
    ("磷", "磷", "Phosphorus"),
    ("氯", "氯", "Chlorine"),
    ("氩", "氬", "Argon"),
    ("钙", "鈣", "Calcium"),
    ("钪", "鈧", "Scandium"),
    ("钒", "釩", "Vanadium"),
    ("铬", "鉻", "Chromium"),
    ("锰", "錳", "Manganese"),
    ("钴", "鈷", "Cobalt"),
    ("镍", "鎳", "Nickel"),
    ("锌", "鋅", "Zinc"),
    ("镓", "鎵", "Gallium"),
    ("锗", "鍺", "Germanium"),
    ("砷", "砷", "Arsenic"),
    ("硒", "硒", "Selenium"),
    ("溴", "溴", "Bromine"),
    ("氪", "氪", "Krypton"),
    ("铷", "銣", "Rubidium"),
    ("锶", "鍶", "Strontium"),
    ("钇", "釔", "Yttrium"),
    ("锆", "鋯", "Zirconium"),
    ("铌", "鈮", "Niobium"),
    ("钼", "鉬", "Molybdenum"),
    ("锝", "鍀", "Technetium"),
    ("钌", "釕", "Ruthenium"),
    ("铑", "銠", "Rhodium"),
    ("钯", "鈀", "Palladium"),
    ("镉", "鎘", "Cadmium"),
    ("铟", "銦", "Indium"),
    ("碲", "碲", "Tellurium"),
    ("碘", "碘", "Iodine"),
    ("氙", "氙", "Xenon"),
    ("钡", "鋇", "Barium"),
    ("镧", "鑭", "Lanthanum"),
    ("铈", "鈰", "Cerium"),
    ("镨", "鐠", "Praseodymium"),
    ("钕", "釹", "Neodymium"),
    ("钷", "鉕", "Promethium"),
    ("钐", "釤", "Samarium"),
    ("铕", "銪", "Europium"),
    ("钆", "釓", "Gadolinium"),
    ("铽", "鋱", "Terbium"),
    ("镝", "鏑", "Dysprosium"),
    ("钬", "鈥", "Holmium"),
    ("铒", "鉺", "Erbium"),
    ("铥", "銩", "Thulium"),
    ("镱", "鐿", "Ytterbium"),
    ("镥", "鎦", "Lutetium"),
    ("铪", "鉿", "Hafnium"),
    ("钽", "鉭", "Tantalum"),
    ("铼", "錸", "Rhenium"),
    ("锇", "鋨", "Osmium"),
    ("铱", "銥", "Iridium"),
    ("铊", "鉈", "Thallium"),
    ("铋", "鉍", "Bismuth"),
    ("钋", "釙", "Polonium"),
    ("砹", "砈", "Astatine"),
    ("氡", "氡", "Radon"),
    ("钫", "鍅", "Francium"),
    ("镭", "鐳", "Radium"),
    ("锕", "錒", "Actinium"),
    ("钍", "釷", "Thorium"),
    ("镤", "鏷", "Protactinium"),
    ("镎", "錼", "Neptunium"),
    ("钚", "鈽", "Plutonium"),
    ("镅", "鋂", "Americium"),
    ("锔", "鋦", "Curium"),
    ("锫", "鉳", "Berkelium"),
    ("锎", "鉲", "Californium"),
    ("锿", "鑀", "Einsteinium"),
    ("镄", "鐨", "Fermium"),
    ("钔", "鍆", "Mendelevium"),
    ("锘", "鍩", "Nobelium"),
    ("铹", "鐒", "Lawrencium"),
    ("𬬻", "鑪", "Rutherfordium"),
    ("𬭊", "𨧀", "Dubnium"),
    ("𬭳", "𨭎", "Seaborgium"),
    ("𬭛", "𨨏", "Bohrium"),
    ("𬭶", "𨭆", "Hassium"),
    ("鿏", "䥑", "Meitnerium"),
    ("𫟼", "鐽", "Darmstadtium"),
    ("𬬭", "錀", "Roentgenium"),
    ("鿔", "鎶", "Copernicium"),
    ("鿭", "鉨", "Nihonium"),
    ("𫓧", "鈇", "Flerovium"),
    ("镆", "鏌", "Moscovium"),
    ("𫟷", "鉝", "Livermorium"),
    ("鿬", "鿬", "Tennessine"),
    ("鿫", "鿫", "Oganesson"),
)
FIELDS = {
    "elevation": r"海拔|\belevation\b",
    "mean_depth": r"平均深度|\b(?:average|mean) depth\b",
    "max_depth": r"最大深度|\bmax(?:imum|\.) depth\b",
    "area": r"面[积積]|\barea\b",
    "symbol": r"(?:元素|化[学學])?符[号號]|\bsymbol\b",
    "atomic_number": (
        r"原子(?:序[数數号號]|[编編][号號])|"
        r"[周週]期表(?:中|上|里|裡)?(?:的)?序[号號]|\batomic number\b"
    ),
    "name": r"哪[种種个個]|叫什[么麼]|名[稱称]|英文名|中文名|what (?:is it called|element)",
    "formula": r"(?:化[学學]|分子|分子结构)式|\b(?:molecular |chemical )?formula\b",
    "group": r"族[号號]|第[几幾]族|[哪何]一?族|\bgroup(?: number)?\b",
    "period": r"[周週]期(?!表)|\bperiod(?: number)?\b",
    "boiling_point": r"沸[点點]|\bboiling point\b",
    "mass": r"原子(?:量|[质質]量)|\batomic (?:weight|mass)\b",
    "density": r"密度|\bdensity\b",
    "melting_point": r"熔[点點]|melting point",
    "date": r"日期|哪一天|\bdate\b",
}
LANGS = {"eng": "en", "en": "en", "zho": "zh", "chi": "zh", "zh": "zh", "cmn": "zh"}


def language_codes(row):
    codes = re.split(r"[,;\s]+", (row.get("language") or "").lower())
    return {LANGS.get(code.split("-")[0], code) for code in codes if code}


def matches(text):
    """A single Han character inside an unrelated noun is not an entity mention."""
    for group in NAMES:
        for word in dict.fromkeys(group):
            term = re.escape(word)
            if word.isascii():
                pattern = rf"(?<![a-z]){term}(?![a-z])"
            elif len(word) == 1:
                # Require a boundary or a grammatical cue on BOTH sides. Keep
                # longer aliases intact, e.g. 水银 must never also identify 银.
                left = (
                    r"(?<![\u3400-\u9fff\U00020000-\U000323af])|(?<=元素)|(?<=核对)|(?<=查)|(?<=[问和与及是])"
                    r"|(?<=给出)|(?<=給出)|(?<=列出)|(?<=查询)|(?<=查詢)"
                    r"|(?<=查证)|(?<=查證)|(?<=核实)|(?<=核實)"
                )
                right = (
                    r"(?![\u3400-\u9fff\U00020000-\U000323af])"
                    r"|(?=元素|原子|化学|符号|[的在和与及是])"
                )
                pattern = rf"(?:{left}){term}(?:{right})"
            else:
                pattern = term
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
        db = getattr(getattr(ctx, "config", None), "alias_db", None)
        aligned = lookup(db, self.original, focus)
        linked = [m["title"] for m in aligned]
        from .toponyms import expand

        languages = {code for row in focus for code in language_codes(row)}
        places, queries = expand(
            (EXCLUSION.split(part, 1)[0] for part in RESUME.split(self.original)), languages
        )
        plan.aliases = list(dict.fromkeys([*local, *linked, *seeds, *queries, *aliases]))[:10]
        if trace:
            trace.data["intent"] = dict(
                **asdict(self),
                redirects=redirects,
                aligned=aligned,
                place_names=places,
                place_queries=[q for q in queries if q in plan.aliases],
                entities=[name for name, _ in groups],
                unverified_suggestions=[name for name, _ in suggested],
                aliases=plan.aliases,
                effective_languages=sorted({code for row in focus for code in language_codes(row)}),
            )


EXCLUSION = re.compile(
    r"(?:不要|无需|不必|排除|忽略|而非|而不是|不需要|别列|不含|不用|不列)"
    r"|\b(?:not|without|ignore|excluding|omit|except|rather than|instead of)\b(?!\s+only)",
    re.I,
)
RESUME = re.compile(r"[，,。；;？！?!\n]|但是|只[要需查]|而是|\b(?:but|only|instead give)\b", re.I)


def requested_fields(question):
    """Parse each positive clause once, keeping exclusions out of downstream verification."""
    # "Area" can be the head noun of a remembered location, before the field request.
    question = re.sub(
        r"\b(I (?:recall|remember) (?:an?|the) (?:mountainous|forested|urban|rural|"
        r"geographical|coastal|protected)) area(?= (?:in|near|between|that|which|along)\b)",
        r"\1 region",
        question,
        flags=re.I,
    )
    positives = []
    for clause in RESUME.split(question):
        positive = EXCLUSION.split(clause, maxsplit=1)[0]
        if positive:
            positives.append(positive)
    # Geographic collective nouns are not requests for a periodic table group.
    positives = [
        re.sub(r"\bgroup of (?:islands|lakes|mountains|rivers)\b", "", s, flags=re.I)
        for s in positives
    ]
    return [
        k for k, pattern in FIELDS.items() if any(re.search(pattern, s, re.I) for s in positives)
    ]


def analyse(question, rows):
    language = "zh" if re.search(r"[\u3400-\u9fff\U00020000-\U000323af]", question) else "en"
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
    fields = requested_fields(question)
    return Intent(question, language, answer, search, fields, [r["id"] for r in rows])
