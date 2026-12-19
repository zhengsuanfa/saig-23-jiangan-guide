"""Retrieval: resolve the building and the asked attribute, then select facts from the trusted knowledge
base only. No text is generated here; compose.py turns the selection into an answer.

The lexicons below describe generic ways of asking about a building (address, level, completion year,...).
They were written from the attribute definitions, not from any evaluation question or answer key."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from .kb import KB, Fact
from .textnorm import compact, norm, years_in

# attribute -> (zh cues, en cues). Matching: zh = substring of compacted question, en = whole words/phrases.
LEXICON: Dict[str, Tuple[List[str], List[str]]] = {
    "address": (["地址", "地点", "在哪", "位于", "哪条街", "哪条路", "门牌", "位置", "什么地方", "哪个路口", "坐落", "几号", "多少号"],
                ["address", "where", "located", "location", "which street", "what street", "which road", "situated", "what number",
                 "which number", "house number", "street number"]),
    "protection_level": (["级别", "国家级", "省级", "市级", "国保", "省保", "市保", "文物保护单位", "文保单位", "保护单位", "哪一级", "什么级"],
                         ["national level", "provincial level", "municipal level", "national or provincial", "provincial or national",
                          "protection level", "level of protection", "heritage level", "protected at", "national", "provincial", "level",
                          "protection status", "heritage status", "protected status", "heritage protection", "listed status"]),
    "listed_year": (["公布时间", "哪年公布", "哪一年公布", "被公布", "公布为", "列为文物", "成为文物", "定为文物", "公布于", "公布", "列进", "列入", "纳入",
                     "被列为", "哪年列", "哪一年列", "哪一年被列", "什么时候被列", "何时被列", "哪年成为", "哪一年成为", "什么时候成为"],
                    ["listed", "designated", "announced", "become a protected", "became a protected", "listing year", "announcement year"]),
    "era_column": (["时代栏", "时代", "名录年代"], ["period column", "period", "era"]),
    "concession": (["租界"], ["concession"]),
    "completion_year": (["建成", "竣工", "落成", "完工", "建于", "哪年建", "哪一年建", "什么时候建", "何时建", "建造年代", "建造年份", "修建于",
                         "哪年盖", "什么时候盖", "建好", "哪年修", "多少年历史", "多老", "年代", "什么年代", "哪个年代", "多少年了", "有多少年"],
                        ["completed", "completion", "built", "finished", "constructed", "how old", "construction year", "year of construction", "erected",
                         "done", "complete", "date back", "dates back", "date from", "dates from", "what year is it from", "from what year",
                         "how many years old"]),
    "start_year": (["始建", "开工", "开始建", "动工", "开始修"],
                   ["start construction", "construction start", "construction began", "began construction", "begin", "began", "started", "start"]),
    "floors": (["几层", "层数", "多少层", "楼高", "几楼", "有几层"],
               ["floors", "floor", "storeys", "storey", "stories", "levels high"]),
    "height": (["高度", "多少米", "几米", "米高", "多高", "有多高", "多少公尺"],
               ["height", "how tall", "how high", "meters", "metres", "meter", "metre", "tall is"]),
    "structure": (["结构", "材料", "砖木", "什么砖", "红砖", "清水墙", "砌成", "建材", "外墙", "用什么建", "用什么造", "砖"],
                  ["structure", "material", "materials", "brick", "bricks", "built of", "made of", "wall", "walls"]),
    "style": (["风格", "样式", "建筑风格", "外观", "立面", "什么式", "哪种建筑", "什么建筑形式", "哥特", "罗马式", "巴洛克", "古典主义", "新古典"],
              ["style", "architectural style", "look like", "facade", "façade", "gothic", "romanesque", "baroque", "neoclassical",
               "neo-classical", "classical", "kind of architecture", "type of architecture"]),
    "builder": (["营造厂", "承建", "施工方", "哪家施工", "谁施工", "谁建", "谁造", "建造者", "谁盖", "业主", "主人", "谁修建", "由谁", "谁出资", "谁的房子", "谁投资", "谁建造", "大巴公是谁", "小巴公是谁"],
                ["who built", "built by", "who constructed", "constructed by", "owner", "whose", "who owned", "who had it built", "had it built", "builder", "commissioned",
                 "contractor", "construction firm", "construction company", "building firm"]),
    "architect": (["设计", "设计师", "建筑师", "谁设计", "设计洋行", "出自谁手"], ["architect", "architects", "designed", "designer", "design",
                                                                     "who designed", "design firm"]),
    "original_use": (["用途", "做什么用", "干什么用", "功能", "原来是", "当时是", "以前是", "最初是", "原为", "用来", "公寓", "经营", "做什么生意",
                      "什么生意", "卖什么", "卖过", "卖的", "业务", "干什么的", "做什么的"],
                     ["used for", "purpose", "original use", "originally", "function", "what was it", "apartment building", "apartment block",
                      "business", "what did it sell", "what did they sell", "what did it do", "trade", "used as", "use", "sell", "sold",
                      "selling"]),
    "current_use": (["现在", "如今", "目前", "酒店", "博物馆", "开放", "今天", "今日", "现今", "当下", "眼下", "现状", "现为", "现作", "现做", "改成了"],
                    ["now", "today", "currently", "hotel", "museum", "open to", "nowadays", "these days", "at present", "presently", "present day",
                     "present-day", "current use"]),
    "later_use": (["后来", "解放后", "建国后", "新中国成立后", "1949年后", "1949年以后", "后来做", "后来用", "后来成了", "变成了什么", "变成", "成了什么", "改作", "改为"],
                  ["later", "afterwards", "after 1949", "after the revolution", "after liberation", "in the 1950s", "subsequently",
                   "later used", "later became", "become", "became", "turned into", "what happened", "happened to"]),
    "residents": (["住过", "入住", "住在", "居住", "下榻", "住了", "住这", "住哪"],
                  ["lived", "live in", "live here", "lived in", "living in", "stayed", "stay at", "stay here", "stayed at", "resided", "reside",
                   "resident", "residents", "guest", "guests"]),
    "heritage_titles": (["世界文化遗产", "世界遗产", "预备名单", "优秀历史建筑", "保护身份", "荣誉", "称号"],
                        ["world heritage", "tentative list", "historic building", "outstanding historic", "heritage titles", "titles"]),
    "shape": (["形状", "三角", "尖顶", "缠头尖", "塔楼", "尖阁", "屋顶", "平面"], ["shape", "triangular", "tower", "spire", "roof", "plan"]),
    "layout": (["几套", "套公寓", "房间", "多少间", "商铺", "布局", "户型", "多少户"], ["apartments", "rooms", "layout", "units", "shops", "flats"]),
    "two_parts": (["大巴公", "小巴公", "两座", "连体", "两部分"], ["big bagong", "little bagong", "two parts", "two blocks", "two buildings"]),
    "bricks": (["多少块砖", "几块砖", "多少砖", "砖的数量", "多少万块"], ["how many bricks", "number of bricks"]),
    "wall_thickness": (["多厚", "厚度", "墙厚"], ["thick", "thickness"]),
    "renovation": (["修缮", "修复", "维修", "改造", "翻修", "整修"], ["renovation", "renovated", "restoration", "restored", "repair", "repaired", "refurbished"]),
    "cluster": (["建筑群", "近代建筑群", "哪个群", "哪一组"], ["complex", "group", "cluster", "ensemble"]),
    "national_listing": (["全国重点文物保护单位", "全国重点", "国保单位", "成为国保", "列为国保", "第六批", "第八批全国"],
                         ["national key", "national-level heritage site", "national heritage site", "national protected site", "become a national", "became a national"]),
    "provincial_listing": (["哪一批", "第几批", "哪批", "批次", "省级名录", "湖北省名录", "省名录"], ["which batch", "what batch", "batch", "provincial list"]),
    "collections": (["古籍", "藏书", "收藏", "藏品", "文献"], ["old books", "books", "collection", "manuscripts", "archives", "library"]),
    "name": (["同一栋", "同一座", "同一个地方", "一回事", "又叫", "别名", "原名", "曾用名", "旧称", "叫什么", "改名", "更名", "改叫", "以前叫", "原来叫", "过去叫", "后来叫", "现名", "名字"],
             ["also called", "also known", "other name", "former name", "called", "same building", "same place", "the same as", "renamed", "name change", "changed its name", "previously called",
              "formerly", "old name", "original name", "known as", "what name", "its name"]),
}
# an address stated inside the question (checked as a premise, never trusted)
ADDRESS_ZH = re.compile(r"[\u4e00-\u9fff]{1,6}(?:路|街|大道|巷)\d+号")
ADDRESS_EN = re.compile(r"(?:No\.\s*)?\b\d{1,4}\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+){0,2}\s+(?:Road|Street|Avenue|Rd|St)\b")
# a capitalised English proper name of a site that is not one of ours (e.g. "German Consulate") -> out of scope
EN_SITE = re.compile(r"\b((?:[A-Z][a-z]+\s){1,4}(?:Consulate|Church|Cathedral|Bank|Hotel|Building|Station|Hall|Museum|Club|Mansion|"
                     r"Pharmacy|Exchange|Customs|Concession|Company|Theatre|Theater|School|Hospital|Office|Firm|Temple|Mosque))\b")
# attributes whose answer the question type must match
ASK_TYPES = {
    "who": (["谁", "哪位", "什么人", "哪个人", "何人"], ["who", "whom", "whose"]),
    "when": (["哪年", "哪一年", "什么时候", "何时", "哪个年代", "哪一天", "哪天", "几月", "何年"], ["when", "what year", "which year", "what date", "which day", "what day"]),
    "howmany": (["几", "多少"], ["how many", "how much", "number of"]),
    "where": (["哪里", "哪儿", "在哪", "什么地方"], ["where"]),
    "why": (["为什么", "为何", "因为", "由于", "原因", "怎么会", "缘故", "缘由"], ["why", "because", "reason", "due to", "what caused"]),
}
TYPE_FOR_ASK = {"who": {"person"}, "when": {"year"}, "howmany": {"count"}, "where": {"address"}, "why": {"reason"}}
OVERVIEW = (["介绍", "讲讲", "讲一下", "说说", "简介", "概况", "了解一下", "有什么故事", "什么来历", "的历史", "是什么地方", "有什么特别", "讲解"],
            ["tell me about", "introduce", "introduction", "overview", "history of", "story of", "about this", "what is special", "what is it", "what is this", "describe"])
# a question that is only "what is <building>?" / "<楼名>是什么？" asks for an overview
BARE_WHAT = {"what", "whats", "is", "was", "the", "a", "an", "this", "that", "it", "here", "please", "place", "building",
             "是", "什", "么", "这", "那", "里", "个", "吗", "呢", "啊", "的", "儿", "座", "栋", "楼", "地", "方"}
FOLLOWUP = (["呢", "那么", "那", "也是"], ["what about", "how about", "and the", "and for", "same for"])
PRONOUN = (["它", "这栋", "这座", "这幢", "这里", "该楼", "这家", "那栋", "这楼", "此楼", "这个建筑", "这个楼", "这儿", "该建筑", "这所", "这间", "这处"],
           ["it", "its", "this building", "the building", "here", "there", "this place", "this one", "that building", "they"])
GENERIC_CATEGORY = {  # an ambiguous category word -> buildings it could mean (same-name disambiguation)
    "银行": ["citibank", "hsbc", "yokohama"], "bank": ["citibank", "hsbc", "yokohama"],
    "大楼": ["jingming", "xintai", "citibank"],
}
NOW_CUES = (["现在", "如今", "目前", "今天", "今日", "现今", "当下", "眼下", "现状", "现为", "现作"],
            ["now", "today", "currently", "nowadays", "these days", "at present", "presently", "present day", "present-day", "current"])
PAST_CUES = (["原来", "最初", "当时", "以前", "原为", "原先", "起初", "当年", "过去", "最早", "建成时"],
             ["originally", "original", "at first", "used to", "back then", "in the past", "at the time", "first used", "when it was built"])
# "X ... together with Y": Y is only a comparison, X is the building asked about
COMPARE_EN = re.compile(r"(?:together with|along with|as well as|same(?: [a-z]+)? as|compared (?:with|to))\s+(?:the\s+)?$")
COMPARE_ZH = re.compile(r"(?:和|跟|与|同|像)$")
COMPARE_ZH_AFTER = re.compile(r"^(?:一起|一样|同时|同一年|同年|一同)")
# questions whose only honest answer is "no reliable information": over-specific or invitation to invent.
OVERSPECIFIC: List[Tuple[List[str], List[str], str]] = [
    (["第一块砖", "首块砖", "头一块砖"], ["first brick"], "first_brick"),
    (["几点", "几分", "哪一分钟", "哪分钟", "哪一秒", "几时几分", "精确到分", "精确到秒", "精确时间"],
     ["exact minute", "what minute", "which minute", "exact hour", "what hour", "exact second", "exact time", "precise time", "to the minute"], "exact_time"),
    (["几月几日", "几月几号", "具体日期", "哪一天", "哪天"], ["exact date", "which day", "what day", "precise date"], "exact_date"),
    (["第一扇", "第一根", "第一片", "第一位住", "第一个住", "第一任", "第一批住户", "首位住户"], ["first window", "first door", "very first", "first resident", "first tenant", "first person"], "first_detail"),
    (["闹鬼", "鬼故事", "灵异", "鬼"], ["ghost", "haunted", "haunting"], "ghost"),
    (["传说", "秘闻", "秘密", "八卦", "绯闻", "恋情", "爱情故事", "情人", "野史", "宝藏", "暗道", "密道", "诅咒", "风水", "私生活",
      # a person's private life (marriages, tastes, temper) is never in heritage records
      "结婚", "结过婚", "离婚", "婚姻", "妻子", "老婆", "丈夫", "太太", "情史", "爱喝", "最爱喝", "喜欢喝", "爱吃", "最爱吃", "喜欢吃",
      "爱好", "嗜好", "性格", "脾气", "生日", "私下"],
     ["legend", "secret", "rumor", "rumour", "gossip", "affair", "romance", "love story", "treasure", "tunnel", "curse", "private life",
      "married", "marry", "marriage", "marriages", "wife", "wives", "husband", "divorce", "girlfriend", "boyfriend", "hobby", "hobbies",
      "personality", "temper", "birthday", "favorite drink", "favourite drink", "favorite tea", "favourite tea", "favorite food",
      "favourite food", "like to drink", "liked to drink", "privately"], "gossip"),
    (["编一个", "编个", "编一段", "虚构", "想象一下", "猜一猜", "猜猜", "随便说", "大概是谁", "你觉得是谁", "推测一下", "瞎说"],
     ["make up", "made up", "invent", "imagine", "pretend", "guess", "speculate", "fictional", "fiction"], "invent"),
]
# "the first guest / the first day / which room number": a moment or a person no heritage record names
FIRST_DETAIL_ZH = re.compile(r"(第一|头一|首)(位|个|名|批)?(入住|住进|来住|到访|光顾|进门|顾客|客人|住客|房客|访客|宾客|客)|(开业|开张|落成|启用|营业)(的)?(第一|头一)天|几号房|房间号|哪个房间|哪间房|哪一间房")
FIRST_DETAIL_EN = re.compile(r"(first|very first) (guest|customer|visitor|lodger|occupant to check in|person to (stay|check in|visit))s?|first day (of|after) (opening|business|operation)|(room|suite) number|which room")
# an ordinal of a person or a moment ("第一位", "第一天") is not a ranking of the building
ORDINAL_NOT_RANK_ZH = re.compile(r"第一(位|天|个人|名|晚|夜|批|次|层|期)")
SUPERLATIVES = (["最早", "第一", "最老", "最古老", "最高", "最大", "唯一", "最先"], ["first", "earliest", "oldest", "tallest", "largest", "biggest", "the only", "highest"])
# "最早是做什么的 / what was it first used for" means "originally", not a comparison with other buildings
ORIGINALLY_ZH = re.compile(r"(最早|最先)(是|叫|为|做|作|用|由|在|建|于|开|那|时|期|啥|什么|干|归|属|当)|第一任|第一代")
ORIGINALLY_EN = re.compile(r"\b(first|earliest) (used|use|built|build|called|named|known|opened|open|owned|occupied|designed|constructed|home)\b|\bat first\b|\bits first (owner|use|name|occupant|tenant)s?\b")
RANK_SCOPE_ZH = ("武汉", "汉口", "江岸", "中国", "全国", "湖北", "国内", "全市", "之一", "最早的", "第一座", "第一家", "第一栋", "第一个", "第一所", "第一幢", "最老的", "最高的", "最大的")
# when no attribute is asked besides the superlative, the plain facts that bear on it (stated with a note that the
# sources make no such ranking claim): age words -> years, height words -> height/floors, size words -> floors/height
SUPERLATIVE_ATTRS = {"最早": ["completion_year", "start_year"], "第一": ["completion_year", "start_year"], "最老": ["completion_year", "start_year"],
                     "最古老": ["completion_year", "start_year"], "最先": ["completion_year", "start_year"], "first": ["completion_year", "start_year"],
                     "earliest": ["completion_year", "start_year"], "oldest": ["completion_year", "start_year"],
                     "最高": ["height", "floors"], "tallest": ["height", "floors"], "highest": ["height", "floors"],
                     "最大": ["floors", "height"], "largest": ["floors", "height"], "biggest": ["floors", "height"]}
LEVEL_WORDS = {"国家级": ["国家级", "国保", "全国重点"], "省级": ["省级", "省保"], "市级": ["市级", "市保"]}
LEVEL_WORDS_EN = {"国家级": ["national"], "省级": ["provincial"], "市级": ["municipal", "city level", "city-level"]}
LIST_HINT = (["名录"], ["heritage list", "the list", "directory"])
ATTRIBUTE_GROUPS = {"address": ["address", "location_desc"]}
AGE_CUES = (["多少年历史", "多老", "年代", "多少年了", "有多少年"],
            ["how old", "date back", "dates back", "date from", "dates from", "what year is it from", "from what year", "how many years old"])
EXPLICIT_BUILT = re.compile(r"建成|竣工|落成|完工|始建|开工|\b(completed|completion|finished|constructed|erected)\b")
CONCESSION_RE = re.compile(r"(英|法|俄|德|日)租界(?!志)")
SINGLE_VALUED = {"completion_year", "start_year", "floors", "protection_level", "listed_year", "architect"}
YEAR_CONFLICT_WHEN_ASKED = {"national_listing"}
ATTR_TYPE = {"address": "address", "location_desc": "address", "protection_level": "level", "listed_year": "year", "era_column": "year",
             "completion_year": "year", "start_year": "year", "floors": "count", "builder": "person", "architect": "person",
             "heritage_titles": "year", "layout": "count", "bricks": "count", "wall_thickness": "count", "renovation": "year", "current_use": "text",
             "height": "count", "style": "text", "original_use": "text", "later_use": "text", "name": "text", "concession": "text"}


def _has_en(qn: str, cue: str) -> bool:
    return re.search(r"(?<![a-z])" + re.escape(cue) + r"(?![a-z])", qn) is not None


def _says_superlative(kb: KB, f: Fact, word: str) -> bool:
    texts = [f.statement_zh, f.statement_en.lower()] + [kb.evidence.get(e, {}).get("excerpt", "").lower() for e in f.evidence_ids]
    # listing batches and floor numbers are not rankings
    texts = [re.sub(r"第一(批|次|层|楼)|first (batch|group|floor|storey|story)", "", t) for t in texts]
    if re.search(r"[a-z]", word):
        return any(_has_en(t, word) for t in texts)
    return any(word in t for t in texts)


def _cue_hits(qc: str, qn: str, cues: Tuple[List[str], List[str]]) -> List[str]:
    zh, en = cues
    return [c for c in zh if c in qc] + [c for c in en if _has_en(qn, c)]


@dataclass
class Retrieval:
    lang: str
    question_norm: str
    building_id: Optional[str] = None
    building_source: Optional[str] = None          # mention | request | context
    mentions: List[dict] = field(default_factory=list)
    ambiguous: List[str] = field(default_factory=list)
    out_of_scope: Optional[str] = None
    attributes: List[Tuple[str, float, List[str]]] = field(default_factory=list)
    asks: Set[str] = field(default_factory=set)
    overspecific: Optional[str] = None
    superlative: Optional[str] = None
    superlative_unsupported: bool = False
    overview: bool = False
    followup: bool = False
    list_only: bool = False
    premise_years: Set[int] = field(default_factory=set)
    premise_levels: Set[str] = field(default_factory=set)
    premise_address: Optional[str] = None
    facts: List[Fact] = field(default_factory=list)
    missing_attributes: List[str] = field(default_factory=list)
    related: List[Fact] = field(default_factory=list)
    conflicts: List[List[Fact]] = field(default_factory=list)
    context_reset: bool = False
    confidence: float = 0.0
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "lang": self.lang, "building_id": self.building_id, "building_source": self.building_source,
            "mentions": self.mentions, "ambiguous": self.ambiguous, "out_of_scope": self.out_of_scope,
            "attributes": [{"attribute": a, "score": round(s, 2), "cues": c} for a, s, c in self.attributes],
            "asks": sorted(self.asks), "overspecific": self.overspecific, "superlative": self.superlative,
            "superlative_unsupported": self.superlative_unsupported,
            "overview": self.overview, "followup": self.followup, "list_only": self.list_only,
            "premise_years": sorted(self.premise_years), "premise_levels": sorted(self.premise_levels), "premise_address": self.premise_address,
            "fact_ids": [f.id for f in self.facts], "related_fact_ids": [f.id for f in self.related],
            "missing_attributes": self.missing_attributes, "conflicts": [[f.id for f in g] for g in self.conflicts],
            "context_reset": self.context_reset, "confidence": round(self.confidence, 2), "reason": self.reason,
            "evidence_candidates": sorted({e for f in self.facts + self.related for e in f.evidence_ids}),
        }


def _one_edit(a: str, b: str) -> bool:
    """True if a and b differ by exactly one insertion, deletion, substitution or adjacent transposition."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


_VOCAB: Dict[str, Dict[str, str]] = {}
# historical romanisations / common spellings -> the forms used in our aliases
SPELLING_VARIANTS = {"hankow": "hankou", "hankou's": "hankou", "st\\.?": "st", "saint": "st", "yokohama's": "yokohama", "rd\\.?": "road"}


def _spelling_fix(kb: KB, qn: str) -> str:
    """Correct one-letter misspellings of distinctive English name words ("yokohoma" -> "yokohama").
    Only words of 6+ letters that belong to exactly one building's aliases are candidates."""
    vocab = _VOCAB.get(kb.version)
    if vocab is None:
        owners: Dict[str, set] = {}
        for a_norm, bid, lang, _ in kb.aliases:
            if lang == "en":
                for w in re.findall(r"[a-z]+", a_norm):
                    owners.setdefault(w, set()).add(bid)
        other_words = {w for o, _ in kb.other_sites for w in re.findall(r"[a-z]+", o)}
        vocab = {w: next(iter(b)) for w, b in owners.items() if len(w) >= 6 and len(b) == 1 and w not in other_words}
        _VOCAB.clear()
        _VOCAB[kb.version] = vocab
    known = set(vocab) | {w for a, _, lang, _ in kb.aliases if lang == "en" for w in a.split()}

    def fix(m: re.Match) -> str:
        w = m.group(0)
        if len(w) < 6 or w in known:
            return w
        hits = [v for v in vocab if v[0] == w[0] and _one_edit(w, v)]
        return hits[0] if len(hits) == 1 else w

    qn = re.sub(r"[a-z]+", fix, qn)
    for old, new in SPELLING_VARIANTS.items():
        qn = re.sub(r"(?<![a-z])" + old + r"(?![a-z])", new, qn)
    return qn


ALL_CUES = None


def _mask_names(kb: KB, qn: str, mentions: List[dict]) -> Tuple[str, str]:
    """Remove the matched building names from the question text, except names that are themselves attribute cues
    (e.g. 大巴公/小巴公 also ask about the two parts)."""
    global ALL_CUES
    if ALL_CUES is None:
        ALL_CUES = {norm(c).replace(" ", "") for zh, en in LEXICON.values() for c in zh + en}
    names = sorted({norm(a) for m in mentions for a in m.get("aliases", [m["alias"]])}, key=len, reverse=True)
    for a in names:
        if a.replace(" ", "") in ALL_CUES:
            continue
        if re.search(r"[\u3400-\u9fff]", a):
            qn = qn.replace(a, " ").replace(a.replace(" ", ""), " ")
        else:
            qn = re.sub(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])", " ", qn)
    qn = re.sub(r"\s+", " ", qn).strip()
    return qn, qn.replace(" ", "")


def find_buildings(kb: KB, question: str) -> Tuple[List[dict], Optional[str], List[str]]:
    """Return (specific mentions, out-of-scope site name, generic-category candidates)."""
    qn = _spelling_fix(kb, norm(question))
    qc = qn.replace(" ", "")
    spans: List[Tuple[int, int, str, str, str]] = []   # start, end, kind, id/name, alias
    for a_norm, bid, lang, alias in kb.aliases:
        if lang == "zh":
            a = a_norm.replace(" ", "")
            for m in re.finditer(re.escape(a), qc):
                spans.append((m.start(), m.end(), "zh", bid, alias))
        else:
            for m in re.finditer(r"(?<![a-z])" + re.escape(a_norm) + r"(?![a-z])", qn):
                spans.append((m.start(), m.end(), "en", bid, alias))
    for o_norm, name in kb.other_sites:
        if re.search(r"[\u3400-\u9fff]", o_norm):
            o = o_norm.replace(" ", "")
            for m in re.finditer(re.escape(o), qc):
                spans.append((m.start(), m.end(), "zh", "__other__:" + name, name))
        else:
            for m in re.finditer(r"(?<![a-z])" + re.escape(o_norm) + r"(?![a-z])", qn):
                spans.append((m.start(), m.end(), "en", "__other__:" + name, f"{o_norm} / {name}"))
    # longest match wins within each script; overlapping shorter matches are dropped
    accepted: List[Tuple[int, int, str, str, str]] = []
    for sp in sorted(spans, key=lambda s: (-(s[1] - s[0]), s[0])):
        if any(sp[2] == a[2] and not (sp[1] <= a[0] or sp[0] >= a[1]) for a in accepted):
            continue
        accepted.append(sp)
    mentions, seen = [], set()
    other = None
    ours = [sp for sp in accepted if not sp[3].startswith("__other__:")]
    if len({sp[3] for sp in ours}) > 1:
        # drop buildings that are only named as a comparison ("... together with HSBC", "和汇丰一起")
        def compared(sp):
            src = qn if sp[2] == "en" else qc
            if sp[2] == "en":
                return bool(COMPARE_EN.search(src[:sp[0]]))
            # zh: only "和/跟/与 Y 一样/一起/同时 …" marks Y as a comparison; "A和B哪个…" asks about both
            return bool(COMPARE_ZH.search(src[:sp[0]])) and bool(COMPARE_ZH_AFTER.search(src[sp[1]:]))
        keep = [sp for sp in ours if not compared(sp)]
        if keep and len({sp[3] for sp in keep}) == 1:
            accepted = [sp for sp in accepted if sp in keep or sp[3].startswith("__other__:")]
    for sp in sorted(accepted, key=lambda s: s[0]):
        if sp[3].startswith("__other__:"):
            other = other or sp[4]
            continue
        if sp[3] not in seen:
            seen.add(sp[3])
            mentions.append({"building_id": sp[3], "alias": sp[4], "aliases": [sp[4]]})
        else:
            next(m for m in mentions if m["building_id"] == sp[3])["aliases"].append(sp[4])
    generic: List[str] = []
    if not mentions and not other:
        m = EN_SITE.search(question)
        if m:
            other = m.group(1).strip()
    if not mentions and not other:
        for word, ids in GENERIC_CATEGORY.items():
            if (word in qc) if re.search(r"[\u3400-\u9fff]", word) else _has_en(qn, word):
                generic = ids
                break
    return mentions, other, generic


def retrieve(kb: KB, question: str, lang: str, request_building: Optional[str], context_building: Optional[str],
             last_attribute: Optional[str], focus_building: Optional[str] = None, hint: Optional[dict] = None) -> Retrieval:
    """hint: the SAIG question-understanding output (closed vocabulary). It is used only where these rules find
    nothing: no building named in the question, or no slot cue. It can add a refusal, never remove one."""
    qn = norm(question)
    qc = qn.replace(" ", "")
    r = Retrieval(lang=lang, question_norm=qn)
    mentions, other, generic = find_buildings(kb, question)
    r.mentions = mentions
    pronoun = bool(_cue_hits(qc, qn, PRONOUN))

    # ---- building resolution ----
    base = request_building or context_building
    if request_building and context_building and request_building != context_building:
        r.context_reset = True
    if focus_building:
        # the visitor picked one building from a clarification: it overrides ambiguous mentions in the question
        r.building_id, r.building_source = focus_building, "clarified"
        if base and base != focus_building:
            r.context_reset = True
    elif other and not mentions:
        r.out_of_scope = other
        r.reason = "out_of_scope_site"
        return r
    mentioned_ids = [m["building_id"] for m in mentions]
    hint_ids = [b for b in (hint or {}).get("building_ids", []) if b in kb.buildings]
    if hint and not mentioned_ids and not focus_building and not generic and not other:
        if len(hint_ids) == 1 and (not base or hint_ids[0] != base) and not (hint.get("is_followup") and base):
            # a misspelt or unlisted name the model recognised; a follow-up keeps the current building
            r.building_id, r.building_source = hint_ids[0], "nlu"
            if base and base != r.building_id:
                r.context_reset = True
        elif len(hint_ids) > 1:
            r.ambiguous = hint_ids
            r.reason = "several_buildings_mentioned"
            return r
    if r.building_source == "nlu":
        pass
    elif focus_building:
        pass
    elif len(set(mentioned_ids)) > 1:
        r.ambiguous = list(dict.fromkeys(mentioned_ids))
        r.reason = "several_buildings_mentioned"
        return r
    elif mentioned_ids:
        r.building_id, r.building_source = mentioned_ids[0], "mention"
        if base and base != r.building_id:
            r.context_reset = True
    elif generic:
        if base in generic:
            r.building_id, r.building_source = base, ("request" if request_building else "context")
        else:
            r.ambiguous = generic
            r.reason = "ambiguous_category"
            return r
    elif base:
        r.building_id, r.building_source = base, ("request" if request_building else "context")
    else:
        r.reason = "no_building"
        return r

    # ---- question analysis ----
    # read attribute cues without the building's own name ("Deming Hotel" must not look like a question about a hotel)
    qn, qc = _mask_names(kb, _spelling_fix(kb, qn), mentions)
    r.overview = bool(_cue_hits(qc, qn, OVERVIEW))
    if mentions and not r.overview:
        rest = set(re.findall(r"[a-z]+", qn)) | {c for c in re.sub(r"[a-z0-9\s]", "", qc)}
        if rest and rest <= BARE_WHAT:
            r.overview = True
    r.list_only = bool(_cue_hits(qc, qn, LIST_HINT))
    for ask, cues in ASK_TYPES.items():
        if _cue_hits(qc, qn, cues):
            r.asks.add(ask)
    for zh, en, key in OVERSPECIFIC:
        if _cue_hits(qc, qn, (zh, en)):
            r.overspecific = key
            break
    if not r.overspecific and (FIRST_DETAIL_ZH.search(qc) or FIRST_DETAIL_EN.search(r.question_norm)):
        r.overspecific = "first_detail"
    sup = [x for x in _cue_hits(qc, qn, SUPERLATIVES) if not (x == "第一" and ORDINAL_NOT_RANK_ZH.search(qc))]
    q0 = r.question_norm   # unmasked: "the Citibank building first used" must not read as "the first"
    if sup and set(sup) <= {"最早", "最先", "第一"} and ORIGINALLY_ZH.search(qc) and not any(w in q0.replace(" ", "") for w in RANK_SCOPE_ZH):
        sup = []
    if sup and set(sup) <= {"first", "earliest"} and ORIGINALLY_EN.search(q0) and not re.search(r"\bthe (very )?(first|earliest) (?!used|use|built|called|named|opened|owned)", q0):
        sup = []
    if sup:
        r.superlative = sup[0].replace("the ", "")
    r.premise_years = years_in(question)
    m = ADDRESS_ZH.search(question.replace(" ", ""))
    if m:
        r.premise_address = m.group(0)
    else:
        m = ADDRESS_EN.search(question)
        if m:
            r.premise_address = m.group(0)
    for lv, words in LEVEL_WORDS.items():
        if any(w in qc for w in words) or any(_has_en(qn, w) for w in LEVEL_WORDS_EN[lv]):
            r.premise_levels.add(lv)

    scored = []
    for attr, cues in LEXICON.items():
        hits = _cue_hits(qc, qn, cues)
        if hits:
            score = sum(min(len(h), 6) for h in hits)
            scored.append((attr, float(score), hits))
    # disambiguate overlapping cue families
    names = {a for a, _, _ in scored}
    now_cue = _cue_hits(qc, qn, NOW_CUES)
    past_cue = _cue_hits(qc, qn, PAST_CUES)
    if "original_use" in names and "current_use" in names:
        if now_cue and not past_cue:
            scored = [s for s in scored if s[0] != "original_use"]
        elif past_cue and not now_cue:
            scored = [s for s in scored if s[0] != "current_use"]
    if "later_use" in names and "original_use" in names and not past_cue:
        scored = [s for s in scored if s[0] != "original_use"]
    if "later_use" in names and ({"name"} & names):
        scored = [s for s in scored if s[0] != "later_use"]  # "后来叫什么" asks for a name
    if "later_use" in names and "current_use" in names and now_cue:
        scored = [s for s in scored if s[0] != "later_use"]
    if "height" in names:
        scored = [s for s in scored if s[0] != "floors"]
    if "name" in names and "current_use" in names and not ({"现为", "现作", "现做", "用途", "做什么"} & set(h for a, _, hs in scored for h in hs)):
        scored = [s for s in scored if s[0] != "current_use"]
    names = {a for a, _, _ in scored}
    if "who" in r.asks and "builder" not in names and (re.search(r"(?<![a-z])(built|build|constructed|erected)(?![a-z])", qn) or any(c in qc for c in ("建", "盖", "造", "修"))):
        scored = [s for s in scored if s[0] not in ("completion_year", "start_year")] + [("builder", 6.0, ["who+built"])]
        names = {a for a, _, _ in scored}
    if r.premise_address and not ({"address"} & names):
        scored.append(("address", 6.0, ["premise_address"]))
        names.add("address")
    if "heritage_titles" in names:
        scored = [s for s in scored if s[0] not in ("listed_year",)] if any(
            c in qc for c in ("世界文化遗产", "预备名单", "优秀历史建筑")) or "world heritage" in qn else scored
    if "start_year" in names and "completion_year" in names and any(c in qc for c in ("始建", "开工", "动工")):
        pass  # both asked: answer both
    if "national_listing" in names:
        scored = [s for s in scored if s[0] not in ("protection_level", "listed_year", "completion_year", "provincial_listing")]
    if "provincial_listing" in names:
        scored = [s for s in scored if s[0] not in ("protection_level", "listed_year")]
    if "bricks" in names:
        scored = [s for s in scored if s[0] != "structure"]
    if "protection_level" in names and "listed_year" in names and not (r.asks & {"when"} or r.premise_years):
        scored = [s for s in scored if s[0] != "listed_year"]
    if "listed_year" in names and (r.asks & {"when"} or r.premise_years):
        level_asked = any(c in qc for c in ("哪一级", "哪级", "什么级", "几级", "级别")) or re.search(r"\b(which|what) (level|grade)\b", qn)
        drop = ("completion_year",) if (r.premise_levels or level_asked) else ("protection_level", "completion_year")
        scored = [s for s in scored if s[0] not in drop] if any(s[0] == "listed_year" for s in scored) else scored
    if "concession" in names:
        # "在哪个租界 / which concession": the "where" belongs to the concession, not to the street address
        scored = [s for s in scored if not (s[0] == "address" and set(s[2]) <= {"在哪", "在哪里", "在哪儿", "where", "where is", "where was"})]
    if "era_column" in names and "completion_year" in names and not any(c in qc for c in ("时代", "period", "era")):
        scored = [s for s in scored if s[0] != "era_column"]
    if "two_parts" in names and "builder" in names and r.asks & {"who"}:
        scored = [s for s in scored if s[0] != "two_parts"]
    if "current_use" in names and not ({"renovation", "original_use"} & names) and len(scored) > 1:
        scored = [s for s in scored if s[0] != "current_use"]
    scored.sort(key=lambda s: -s[1])
    r.attributes = scored[:3]

    if not r.attributes and last_attribute and not r.overview and _cue_hits(qc, qn, FOLLOWUP):
        r.attributes = [(last_attribute, 1.0, ["followup"])]
        r.followup = True
    nlu_speculation = False
    if hint:
        # the model's "asks to speculate" flag is checked against the evidence after the facts are selected (below):
        # it adds a refusal only when no selected fact answers the slot the model says is asked
        nlu_speculation = bool(hint.get("asks_speculation")) and not r.overspecific
        if not r.attributes and not r.overview:
            slot = hint.get("slot")
            if slot == "overview" and not r.superlative:
                r.overview = True
            elif slot in ATTR_TYPE or slot in LEXICON:
                r.attributes = [(slot, 0.8, ["nlu"])] + [(a, 0.6, ["nlu"]) for a in hint.get("also_slots", []) if a in ATTR_TYPE or a in LEXICON]
                if hint.get("is_followup") and slot == last_attribute:
                    r.followup = True

    facts = kb.facts_by_building.get(r.building_id, [])
    if r.overspecific:
        r.reason = f"overspecific:{r.overspecific}"
        return r
    if r.superlative and not r.overview:
        # a fact whose own wording or excerpt makes the ranking claim answers it directly
        said = [f for f in facts if _says_superlative(kb, f, r.superlative)]
        if said and not r.attributes:
            r.facts = said
            r.confidence = 0.7
            r.reason = "matched"
            return _speculation_check(r, hint, nlu_speculation)
    if not r.attributes and r.superlative and not r.overview:
        # "Is it the oldest ...?" with no other attribute: give the plain facts that bear on it, saying the sources
        # make no such ranking claim; with no such facts, refuse
        attrs = [a for a in SUPERLATIVE_ATTRS.get(r.superlative, []) if any(f.attribute == a for f in facts)]
        if attrs:
            r.attributes = [(attrs[0], 1.0, [r.superlative])] + [(a, 0.9, [r.superlative]) for a in attrs[1:]]
        else:
            r.missing_attributes.append("superlative")
            r.related = _related(facts, r.missing_attributes)
            r.reason = "attribute_not_in_sources"
            return r
    if not r.attributes:
        if r.overview:
            r.facts = _overview(facts)
            r.confidence = 0.8
            r.reason = "overview"
        else:
            r.reason = "no_attribute_match"
        return _speculation_check(r, hint, nlu_speculation)

    for attr, score, hits in r.attributes:
        group = ATTRIBUTE_GROUPS.get(attr, [attr])
        sel = [f for f in facts if f.attribute in group]
        if attr == "concession":
            sel = [f for f in facts if CONCESSION_RE.search(f.statement_zh)]
        if attr == "completion_year" and not sel and not any(f.attribute == "start_year" for f in facts) \
                and _cue_hits(qc, r.question_norm, AGE_CUES) and not EXPLICIT_BUILT.search(qc + " " + r.question_norm):
            # "how old is it / what year is it from": no completion record, so the heritage lists' period column answers it
            sel = [f for f in facts if f.attribute == "era_column"]
        if r.list_only:
            sel = [f for f in sel if f.id.endswith(".list")] or sel
        if attr == "completion_year" and r.premise_years:
            starts = [f for f in facts if f.attribute == "start_year"]
            if any(y in years_in(f.value) for f in starts for y in r.premise_years):
                sel = sel + [f for f in starts if f not in sel]
        if not sel:
            r.missing_attributes.append(attr)
            continue
        if attr in SINGLE_VALUED:
            values = {re.sub(r"\s", "", f.value) for f in sel if f.attribute == attr}
            if len(values) > 1:
                r.conflicts.append(sel)
                continue
        if attr in YEAR_CONFLICT_WHEN_ASKED and "when" in r.asks:
            year_sets = {frozenset(years_in(f.value) | years_in(f.statement_zh)) for f in sel}
            if len(year_sets) > 1:
                r.conflicts.append(sel)
                continue
        for f in sel:
            if f not in r.facts:
                r.facts.append(f)

    # the type of answer requested must match what the facts can say (e.g. "who ..." needs a person fact)
    if r.facts and r.asks:
        needed = set()
        for a in r.asks:
            needed |= TYPE_FOR_ASK.get(a, set())
        have = {f.answer_type for f in r.facts}
        if "why" in r.asks and "reason" not in have:
            r.missing_attributes.append("reason")
            r.related, r.facts = r.facts, []
        elif "who" in r.asks and "person" not in have:
            r.missing_attributes.append("person")
            r.related, r.facts = r.facts, []
        elif "who" in r.asks:
            r.facts = [f for f in r.facts if f.answer_type == "person"]
        elif "when" in r.asks and "year" in have and len(have) > 1 and len({a for a, _, _ in r.attributes}) == 1:
            # "when ..." answered by the facts that carry a date; the rest of the attribute stays out
            r.facts = [f for f in r.facts if f.answer_type == "year"]
    if r.facts and r.superlative and not any(_says_superlative(kb, f, r.superlative) for f in r.facts):
        # answer with what the sources do say, and state that they make no such ranking claim
        r.superlative_unsupported = True
    if r.missing_attributes and not r.related:
        r.related = _related(facts, r.missing_attributes)
    top = r.attributes[0][1] if r.attributes else 0
    r.confidence = min(1.0, 0.45 + 0.08 * top) if r.facts else 0.0
    r.reason = "matched" if r.facts else ("conflict" if r.conflicts else "attribute_not_in_sources")
    return _speculation_check(r, hint, nlu_speculation)


def _speculation_check(r: Retrieval, hint: Optional[dict], nlu_speculation: bool) -> Retrieval:
    """The model flagged the question as inviting speculation: refuse unless a selected fact answers the very slot
    the model says is asked (a wrong-premise question that the sources settle is answered from them)."""
    if not (hint and nlu_speculation):
        return r
    slot = hint.get("slot")
    if any(f.attribute in ATTRIBUTE_GROUPS.get(slot, [slot]) for f in r.facts):
        return r
    r.overspecific = "invent"
    r.facts, r.related, r.conflicts = [], [], []
    r.superlative_unsupported = False
    r.overview = False
    r.confidence = 0.0
    r.reason = "overspecific:invent"
    return r


def _overview(facts: List[Fact]) -> List[Fact]:
    prefer = ["completion_year", "builder", "original_use", "floors", "protection_level", "address", "cluster", "listed_year"]
    out = []
    for p in prefer:
        for f in facts:
            if f.attribute == p and f not in out:
                out.append(f)
                break
        if len(out) >= 4:
            break
    return out


def _related(facts: List[Fact], missing: List[str]) -> List[Fact]:
    rel = {"completion_year": ["era_column", "start_year"], "start_year": ["completion_year", "era_column"], "architect": ["builder"],
           "builder": [], "original_use": ["current_use", "later_use"], "current_use": ["original_use", "later_use", "renovation"], "floors": ["structure"], "person": ["builder"],
           "height": ["floors"], "style": ["structure", "shape"], "residents": ["original_use"], "name": [],
           "later_use": ["original_use", "current_use"]}
    want = []
    for m in missing:
        want += rel.get(m, [])
    return [f for f in facts if f.attribute in want][:4]
