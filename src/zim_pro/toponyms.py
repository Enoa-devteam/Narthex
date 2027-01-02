"""Bounded place-name expansion for retrieval only. Never change the user's question."""

import re
from collections import defaultdict

from .waterways import TERMS

# Extra forms for search, including alternate transliterations. Not an identity proof.
NAMES = {
    "Kootenay": ("库特尼", "庫特尼", "库特奈", "庫特奈"),
    "Vermilion Pass": ("朱砂山口", "弗米利恩山口"),
    "Red Earth Pass": ("红土山口", "紅土山口"),
    "British Columbia": ("不列颠哥伦比亚", "不列顛哥倫比亞", "卑诗省", "卑詩省"),
    "Canada": ("加拿大",),
    "Vancouver Island": ("温哥华岛", "溫哥華島"),
    "Vancouver": ("温哥华", "溫哥華"),
    "Austria": ("奥地利", "奧地利"),
    "Venediger Group": ("威尼斯峰群", "韦内迪格山群", "韋內迪格山群"),
    "Hohe Tauern": ("高陶恩山脉", "高陶恩山脈"),
    "Zillertal Alps": ("齐勒河谷阿尔卑斯山", "齊勒河谷阿爾卑斯山"),
    "Arizona": ("亚利桑那州", "亞利桑那州", "亚利桑那"),
    "Yavapai": ("亚瓦派", "亞瓦派"),
    "Juniper Mountains": ("杜松山脉", "杜松山脈"),
    "Santa Maria Mountains": ("圣玛丽亚山脉", "聖瑪麗亞山脈"),
    "Nishapur": ("内沙布尔", "內沙布爾"),
    "Mashhad": ("马什哈德", "馬什哈德"),
    "Razavi Khorasan": ("拉扎维霍拉桑", "拉扎維霍拉桑"),
    "Iran": ("伊朗",),
    "Norway": ("挪威",),
    "Tasman Sea": ("塔斯曼海",),
    "Auckland": ("奥克兰", "奧克蘭"),
}
variants = defaultdict(list)
for name, english in TERMS.items():
    variants[english].append(name)
for english, names in NAMES.items():
    variants[english].extend(names)
lookup = {name.casefold(): en for en, names in variants.items() for name in [en, *names]}
pattern = re.compile(
    "|".join(
        (rf"(?<![a-z]){re.escape(k)}(?![a-z])" if k.isascii() else re.escape(k))
        for k in sorted(lookup, key=len, reverse=True)
    ),
    re.I,
)


def expand(parts, languages):
    found = {}
    for part in parts:
        for m in pattern.finditer(part):
            if (name := lookup.get(m[0].casefold())) and len(found) < 6:
                found.setdefault(name, m[0])
    english = [en for en, v in found.items() if not v.isascii() and "en" in languages]
    queries = []
    # Prefer a conjunction over searching only a common country name.
    if len(english) > 1:
        queries.append(" ".join(english[-4:]))
    queries.extend(english)
    if "zh" in languages:
        for en, source in found.items():
            queries.extend(x for x in variants[en] if x != source)
    return found, list(dict.fromkeys(queries))[:6]
