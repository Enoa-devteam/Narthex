"""Small offline vocabulary of descriptive cues. Entries never designate an answer."""

import re

from .intent import NAMES
from .landforms import alternate, grouped_predicates, landform
from .relations import related
from .waterways import linked_names, translated_relation

# Map observations, not entities. Repetition and translated synonyms each count once.
FACETS = """
colourless colorless 无色 無色
odourless odorless 无味 无臭 無臭
odour odor smell 气味 氣味
white 白色
yellow 黄色 黃色
orange 橙色
brown 棕色 褐色
red 红色 紅色
blue 蓝色 藍色
green 绿色 綠色
black 黑色
solid 固体 固體
liquid 液体 液體 液态 液態
gas gaseous 气体 氣體 气态
powder 粉末
crystal crystalline 晶体 結晶 结晶
soluble 可溶 易溶
insoluble 难溶 不溶 難溶
flammable combustible 易燃 可燃
toxic poisonous 有毒
radioactive 放射性
stable 稳定 穩定
isotope 同位素
synthetic artificial 人造 人工
temperature 温度 溫度
room 室温 室溫
halogen 卤素 鹵素
lanthanide 镧系 鑭系
actinide 锕系 錒系
alkali 碱金属 鹼金屬
chalcogen 氧族
noble 稀有 惰性
atmosphere atmospheric 大气 大氣
earth 地球
crust 地壳 地殼
air 空气 空氣
semiconductor 半导体 半導體
allotrope 同素异形 同素異形
diamond 金刚石 金剛石
graphite 石墨
spectrum spectral 光谱 光譜
sun solar 太阳 太陽
coolant 冷却剂 冷卻劑
thermometer 温度计 溫度計
aircraft airplane 飞机 飛機
bauxite 铝土矿 鋁土礦
alloy 合金
organic 有机 有機
inorganic 无机 無機
hydrocarbon 烃 烴
alkane 烷烃 烷烴
aromatic 芳香
acid 酸性
alcohol 醇类
hydride 氢化物 氫化物
oxide 氧化物
salt 盐类
dye 染料
pigment 颜料 色素
plant 植物
mineral 矿物 礦物
water 水中 水溶
ammonia 氨气 氨氣
analog analogue 类似物 類似物 类似体
pyrrole 吡咯
shell husk 壳 殼
cashew 腰果
phenolic 酚类 酚類 酚性
lipid 脂质 脂質
urushiol 漆酚
drug pharmaceutical 药物 藥物 药品
cosmetic 化妆品 化妝品
coloring colouring colorant colourant 着色 著色
sulfide sulphide 硫化物
sulfate sulphate 硫酸盐 硫酸鹽
phosphate 磷酸盐 磷酸鹽
metal metallic 金属 金屬
solution 溶液
aqueous 水溶液
heterocyclic 杂环 雜環
isomer 异构体 異構體
flavonoid 黄酮类 黃酮類
rare 稀有的 罕见 罕見
grey gray 灰色
garnet 石榴石
rotator 旋转器 旋轉器
faraday 法拉第
reaction 反应 反應
cholesterol 胆固醇 膽固醇
ozone 臭氧
fungi fungus 真菌
surface 表面
area 面积 面積
sponge 海绵 海綿
coarse 粗糙
catalytic 催化
cyclic 环状 環狀
catalyst 催化剂 催化劑
polymer 聚合物
natural 天然
transparent 透明
fiber fibre 纤维 纖維
leaf leaves 叶片 葉片
seed 种子 種子
root 根部
bark 树皮 樹皮
extract extracted 提取
america 美国 美國
mountain mountains 山峰 高山
range 山脉 山脈
volcano 火山
island 岛屿 島嶼
lake 湖泊
river 河流
freshwater 淡水
salt 盐水 鹽水
border 边界 邊界
northern 北部
southern 南部
eastern 东部 東部
western 西部
national 国家 國家
park 公园 公園
glacier 冰川
peninsula 半岛 半島
reservoir 水库 水庫
coast 海岸
strait 海峡 海峽
bay gulf inlet embayment 海湾 海灣
basin 盆地
desert 沙漠
plain 平原
valley 山谷
plateau 高原
grassland 草原
tropical 热带 熱帶
polar 极地 極地
cold 寒冷
arid 干旱 乾旱
continent 大陆 大陸
archipelago 群岛 群島
marine 海洋
marginal 边缘 邊緣
populated 人口
southernmost 最南端
northernmost 最北端
easternmost 最东端 最東端
westernmost 最西端
between 之间 之間
connect connecting connects
separate separating separates
""".strip().splitlines()
WORDS = {s: row.split()[0] for row in FACETS for s in row.split()}
# Expand phrases before individual Han matches. A compound observation can
# constrain several independent attributes, without naming a target article.
PHRASES = {
    "水溶性": "water soluble",
    "可溶于水": "water soluble",
    "溶于水": "water soluble",
    "不溶于水": "water insoluble",
    "不溶於水": "water insoluble",
    "United States": "america",
}
for simplified, traditional, english, *_ in NAMES:
    for name in (simplified, traditional, english.casefold()):
        WORDS.setdefault(name, english.casefold())
PHRASE = re.compile("|".join(sorted(PHRASES, key=len, reverse=True)), re.I)
EXPAND = {k.casefold(): v for k, v in PHRASES.items()}
NUMBERS = "zero one two three four five six seven eight nine ten".split()
WORDS.update({v: str(k) for k, v in enumerate(NUMBERS)})
HAN_WORDS = re.compile(
    "|".join(sorted((s for s in WORDS if not s.isascii()), key=len, reverse=True))
)
SKIP = set(
    """recall remember like from with that this which what about such have does give know just
identify name english chinese molecular formula symbol atom chemical answer source compound called
material element citation also known often only used give find name describe description please
substance listed article include class group belongs consists containing contain formed
""".split()
)
OPPOSITES = (
    ("solid", "liquid", "gas"),
    ("southernmost", "northernmost"),
    ("easternmost", "westernmost"),
    ("soluble", "insoluble"),
    ("organic", "inorganic"),
    ("white", "black"),
    ("colourless", "red", "yellow", "blue", "green"),
)
REQUEST_DESCRIPTION = re.compile(
    r"\b(?:i recall|i remember|identify (?:this|the)|which (?:compound|element) (?:is|has))\b"
    r"|记得|記得|描述|线索|線索|哪种物质具有|哪种元素具有",
    re.I,
)


def cues(text):
    text = PHRASE.sub(lambda m: " " + EXPAND[m[0].casefold()] + " ", text)
    output = {WORDS[x] for x in HAN_WORDS.findall(text)}
    for word in re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.casefold()):
        if word in SKIP:
            continue
        if (
            word not in WORDS
            and word.endswith("s")
            and len(word) > 4
            and not word.endswith(("ss", "us", "is"))
        ):
            word = word[:-1]
        if word in WORDS or len(word) >= 4 or word.isnumeric():
            output.add(WORDS.get(word, word))
    return output


FEATURES = {
    "bay",
    "peninsula",
    "lake",
    "island",
    "archipelago",
    "mountain",
    "river",
    "volcano",
    "reservoir",
    "desert",
    "glacier",
    "plateau",
    "continent",
    "strait",
    "valley",
    "basin",
}
FEATURE_END = re.compile(
    "("
    + "|".join(
        sorted(
            (re.escape(k) for k, v in WORDS.items() if v in FEATURES and not k.isascii()),
            key=len,
            reverse=True,
        )
    )
    + r")(?=[，。！？；]|$)"
)


def between_matches(question, quote):
    """Both endpoints must be grounded. A shared feature type is not a place name."""
    rel = re.search(r"([^，。；!?！？]{1,80}?)(?:之间|之間)", question)
    if not rel:
        return True
    phrase = re.split(r"位[于於]|坐落[于於]|记得是|記得是|在", rel[1])[-1]
    parts = [p.strip() for p in re.split("[与與和及、]", phrase)]
    if len(parts) != 2 or any(not p for p in parts):
        return False

    if not re.search("[A-Za-z]{3,}", quote):
        a, b = map(re.escape, parts)
        return bool(re.search(rf"(?:{a}[与與和及、]{b}|{b}[与與和及、]{a})(?:之间|之間)", quote))

    def endpoint(name):
        if name in WORDS and WORDS[name] in FEATURES:
            return r"(?:an? |the )?" + re.escape(WORDS[name])
        return re.escape(name)

    a, b = map(endpoint, parts)
    return bool(
        re.search(
            r"\bbetween\s+(?:" + a + r"\s+and\s+" + b + "|" + b + r"\s+and\s+" + a + r")(?!\w)",
            quote,
            re.I,
        )
    )


def feature_matches(question, quote):
    """For a named feature type, require its definition, not a nearby place mention."""
    if not REQUEST_DESCRIPTION.search(question):
        return True
    if not between_matches(question, quote):
        return False
    target = FEATURE_END.search(question)
    if not target:
        return True
    # Cross-language place descriptions need a class in the defining clause.
    definition = re.search(r"\b(?:is|are)\s+(?:an?|the)\s+([^,;.]{1,100})", quote, re.I)
    if not definition:
        return not re.search(r"[A-Za-z]{3,}", quote)
    head = re.split(
        r"\b(?:of|in|on|between|near|lying|located|situated|with)\b",
        definition[1],
        maxsplit=1,
        flags=re.I,
    )[0]
    kinds = cues(head) & FEATURES
    return WORDS[target[1]] in kinds


def consistent(question, quote, stop):
    """Require several distinct matches in a single source and reject incompatible cues."""
    if re.search(r"不是|并非|不含|\b(?:not|never|without)\b", question, re.I):
        return False
    if re.search(r"不是|并非|不含|\b(?:not|never|without)\b", quote, re.I):
        return False
    if REQUEST_DESCRIPTION.search(question) and not related(question, quote):
        return False
    if REQUEST_DESCRIPTION.search(question):
        compound = grouped_predicates(question, quote)
        if compound is False or (compound is None and not linked_names(question, quote)):
            return False
        relation = landform(question, quote)
        if relation is not None:
            return relation
        relation = translated_relation(question, quote)
        if relation is not None:
            return relation
    if not feature_matches(question, quote):
        return False
    parent = re.search(r"\bsub[- ]?family of ([a-z]+)", question, re.I)
    if parent and not re.search(
        r"\bsub[- ]?family of " + re.escape(parent[1]) + r"\b", quote, re.I
    ):
        return False
    # Do not invert "analogue of X" when both names occur in the same lead.
    if "类似物" in question:
        for term in HAN_WORDS.findall(question):
            if not re.search(re.escape(term) + r"的[^，。]{1,6}类似物", question):
                continue
            canonical = WORDS[term]
            if not re.search(
                r"\banalog(?:ue)? of (?:the )?" + re.escape(canonical) + r"\b", quote, re.I
            ):
                return False
    wanted = cues(question) - stop
    if REQUEST_DESCRIPTION.search(question):
        alias = alternate(question, quote)
        if alias is False:
            return False
        if alias:
            wanted.discard("named")
    evidence = cues(quote)
    common = wanted & evidence
    # Geographic superlatives and ordinal ranks are constraints, not loose keywords.
    if REQUEST_DESCRIPTION.search(question) and re.search(
        r"\b(?:area|elevation|depth)\b", question, re.I
    ):
        if not wanted <= evidence:
            return False

    for choices in OPPOSITES:
        group = set(choices)
        if wanted & group and evidence & group and not common & group:
            return False
    if any(k.isnumeric() and k not in evidence for k in wanted):
        return False
    if wanted & WORDS.keys() - evidence:
        return False
    return len(common) >= 3 and len(common) >= len(wanted) * 0.6
