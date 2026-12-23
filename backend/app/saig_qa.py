"""SAIG path for question answering: the model reads the question and writes the answer; the server checks every
sentence against the evidence before anything is released.

1. Which building (`resolve`): the model reads the question with the conversation so far and returns building ids
   from the knowledge base (or says the question is ambiguous, or names a site this guide does not cover).
2. The answer (`write_answer`): the model gets every reviewed fact of that building (fact id + reviewed statement,
   which names its source) and decides itself whether they answer the question. It writes each sentence, including
   refusals ("暂无确切资料…"), premise corrections and clarifying questions.
3. Release checks, the same whatever the model wrote:
   - a sentence that cites fact ids must be supported by those facts (`check_sentence`: known ids, no number, quote
     or name that is not in the cited facts, nearly all wording drawn from them) and must still say what each cited
     fact says (`_keeps_content`); a citation whose content the sentence does not carry is removed;
   - a sentence that cites nothing (`check_note`) may not carry history: no number, quotation, name, hedge
     ("据说", "probably") or wording that is in neither the question nor the knowledge base's building names; it must
     be a refusal, a correction, a confirmation or a question, and a confirmation or correction of a number in the
     question must agree with the cited evidence;
   - a refusal starts with the required "暂无确切资料。" / "No reliable information is currently available.";
   - where the sources disagree on a single-valued attribute (the facts are marked as disagreeing in the prompt), an
     answer may not cite one of them without the others.
   The model gets one chance to repair the sentences that fail; what still fails is dropped. If no supported
   sentence is left for a direct answer, or the gateway fails, the rule path answers and says so.
Whatever happens, the response says which path produced it (`generation.path`).
"""
from __future__ import annotations

import re
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import llm
from .compose import T, Citer, Claim, Composed, suggestions
from .kb import KB, Fact
from .textnorm import numbers_in

REFUSAL = {"zh": "暂无确切资料。", "en": "No reliable information is currently available."}
_REFUSAL_HEAD = {"zh": re.compile(r"^\s*暂无确切资料[。.，,；;:：!！]*\s*"),
                 "en": re.compile(r"^\s*no reliable information( is (currently )?available)?[.,;:!]*\s*", re.I)}

NLU_SYSTEM = """你是“江岸听街”老建筑导览的问题解析器。你只判断游客问的是哪栋楼，绝不回答问题，绝不补充任何史实。
本导览收录的建筑（id：中文名 / 英文名 / 常见别名）：
{buildings}
输出字段：
- building_ids：问题所指的建筑 id。可识别错别字、拼音、英文旧称和简称。问题里没有点名、用了“它、这里、这栋楼、this building”等指代，或明显是接着上文追问时，指上文在讲的楼；没有上文时指游客当前所在的楼。问题点名了别的楼，就用点名的楼。同时问到几栋（比较、并列）就都列出。只能用上面的 id。
- ambiguous：问题里的说法可能指上面好几栋（例如只说“那家银行”“那栋大楼”），上文和当前所在的楼又定不下来时为 true，此时 building_ids 列出所有候选。
- other_site：问题问的是上面没有收录的某个具体地点时，填它的名字；否则为空字符串。
- clarify：ambiguous 为 true，或无法判断问的是哪栋楼时，用游客的语言写一句简短的反问，请游客说明是哪一栋；反问里不得包含任何史实、年份或数字。其他情况为空字符串。
- rewritten：把问题改写成一句意思完整的中文问句（指代换成楼名），不得加入问题里没有的信息。
只输出 JSON 对象：{{"building_ids": [], "ambiguous": false, "other_site": "", "clarify": "", "rewritten": ""}}"""

# the wording of a refusal's second sentence, in the answer's own language (a Chinese example is copied into English answers)
NO_RECORD = {"zh": "本导览收录的资料里没有<问题所问的内容>的记载，不作推测。",
             "en": "The sources collected in this guide do not record <what was asked>, and it does not speculate."}
OUT_OF_SCOPE = {"zh": "本导览只收录江岸区 10 栋老建筑，没有<照问题原话写出所问的内容，如某地有几处某物>的资料。",
                "en": "This guide only covers ten old buildings in Jiang'an District and has nothing on <what was asked, in the question's own words, e.g. how many of something a city has>."}
DISAGREE = {"zh": "本导览收录的资料对<问题所问的内容>说法不一，无法确定。",
            "en": "The sources collected in this guide disagree on <what was asked>, so it cannot be settled."}

ANSWER_SYSTEM = """你是“江岸听街”老建筑导览的讲解员，回答站在老房子前的游客。你只能依据下面列出的“事实”回答。每条事实都摘自公开的地方志、文物保护公告、政府或媒体资料，已经人工核验；事实以外的任何内容，你都当作不知道。

先判断这些事实能不能回答游客的问题，再写回答：
1. 能回答：status 为 "direct"。只挑回答这个问题真正需要的事实（通常 1–3 条），不要把无关的事实搬上来。问的是几栋楼的比较，就分别给出各楼的记载。
2. 问题带着错误前提（年份、层数、级别、地址、人物等说错了），而事实能说明实际情况：status 仍为 "direct"。第一句用一句话指出这个说法与资料记载不符（这一句 fact_ids 为空，不得含任何数字或史实），后面的句子给出资料记载。问题里的说法与资料一致时，可以先用一句简短的话确认（fact_ids 为空）。
3. 不能回答：事实里没有这项内容；或问题要求猜测、编故事、讲传说或灵异、谈人物私生活、给出精确到日或时分的细节；或几条事实对所问内容说法不一、无法判断哪个对。这时 status 为 "unknown"。第一句必须是“{refusal}”；第二句用问题里的原词说明本导览收录的资料里没有什么，例如“{no_record}”不要写成“公开资料没有记载”：资料也许存在，只是本导览没有收录。如果是几条事实说法不一，它们就是记载，不能说没有记载，第二句改为“{disagree}”，再把各条说法连同出处列出来。如果输入注明问题问的是本导览没有收录的地点或范围，第二句改为说明本导览只收录江岸区 10 栋老建筑、没有所问内容的资料，例如“{out_of_scope}”（第二句 fact_ids 为空，不加引号，不得含任何年份、人名或史实）。如果有与问题直接相关、带出处的事实（例如说法不一的几条记载），可以再补充 1–3 句，并列出 fact_ids。
写作规则：
- 有 fact_ids 的句子只能复述所引事实已有的内容：不得增加任何新的年份、数字、人名、机构、地名、评价或推测，不用“据说、可能、也许、大概”这类说法；引号里的原文必须一字不差；尽量沿用事实的原话。
- 有 fact_ids 的句子要写出楼名，并保留出处说法（如“据……记载”“……报道称”）。
- 每句话都必须能单独读懂：不要用“该文、该报道、此楼、该楼、其、它、还称、同时称”这类指代上一句的说法。
- 标有“记载不一致”的事实，要引用就把不一致的几条都引上，分别说明各自出处，不能只挑其中一条。
- 不寒暄、不反问、不加总结；全部用{lang_name}。
只输出 JSON 对象：{{"status": "direct", "sentences": [{{"text": "...", "fact_ids": ["..."]}}]}}"""


def _buildings_block(kb: KB) -> str:
    al: Dict[str, List[str]] = {}
    for _n, bid, _lang, alias in kb.aliases:
        al.setdefault(bid, [])
        if alias not in al[bid] and len(al[bid]) < 10:
            al[bid].append(alias)
    lines = []
    for bid, b in kb.buildings.items():
        lines.append(f"- {bid}：{b['name_zh']} / {b['name_en_short']} / " + "、".join(al.get(bid, [])))
    return "\n".join(lines)


def _validate_nlu(kb: KB):
    def v(obj: Any) -> dict:
        if not isinstance(obj, dict):
            raise ValueError("not an object")
        ids = obj.get("building_ids", [])
        if not isinstance(ids, list) or any(not isinstance(i, str) or i not in kb.buildings for i in ids):
            raise ValueError(f"building_ids must be a list of known ids: {list(kb.buildings)}")
        if not isinstance(obj.get("ambiguous", False), bool):
            raise ValueError("ambiguous must be boolean")
        out = {"building_ids": list(dict.fromkeys(ids)), "ambiguous": bool(obj.get("ambiguous", False))}
        for k, cap in (("other_site", 60), ("clarify", 200), ("rewritten", 200)):
            val = obj.get(k, "") or ""
            if not isinstance(val, str) or len(val) > cap:
                raise ValueError(f"{k} must be a short string")
            out[k] = val.strip()
        return out
    return v


def _history_lines(kb: KB, history: List[dict]) -> str:
    lines = []
    for h in history:
        b = kb.buildings.get(h.get("building_id") or "") or {}
        lines.append(f"游客问：{h['question'][:120]}\n导览答（关于{b.get('name_zh', '未定')}）：{(h.get('answer') or '')[:160]}")
    return "\n".join(lines)


def resolve(kb: KB, question: str, request_building: Optional[str], context_building: Optional[str], history: List[dict],
            request_id: str, conversation_id: Optional[str], deadline: Optional[float] = None) -> Tuple[dict, List[llm.ChatResult]]:
    """Which building(s) the question is about, as the model reads it with the conversation so far."""
    system = NLU_SYSTEM.format(buildings=_buildings_block(kb))
    here = kb.buildings[request_building]["name_zh"] + f"（{request_building}）" if request_building else "无"
    ctx = _history_lines(kb, history) if history else "无"
    if context_building and not history:
        ctx = f"上文在讲 {kb.buildings[context_building]['name_zh']}（{context_building}）"
    msgs = [{"role": "user", "content": f"游客当前所在的楼：{here}\n上文：\n{ctx}\n问题：{question}"}]
    return llm.chat_json(msgs, system=system, validate=_validate_nlu(kb), purpose="nlu", request_id=request_id,
                         max_tokens=300, conversation_id=conversation_id, deadline=deadline)


# --------------------------------------------------------------------------- sentence checks

ZH_FUNCTION = set("的了是在和与及并而且也都就为由于以从对向把被将其之所有这那此该一个座栋幢处位种些各每"
                  "据称说记载介绍报道写道表示显示提到指出称作叫作名为原今现当时年月日间后前曾已还又再更最很较"
                  "建筑楼房屋层栋座幢地方里位置如今目前现在仍然一直成作使用于是即共分别同样另外此外如下包括"
                  "，。、；：“”‘’（）《》？！—…·")
EN_STOP = set("""a an the of in on at to for from by with as and or but is was were are be been being it its this that these those
which who whom whose what when where there here than then also both either each other such into onto over under after before
during since until about according says say said states stated records recorded reports reported notes noted describes described
calls called gives given lists listed writes wrote mentions mentioned report reports article feature source sources text page
building buildings has have had not no""".split())


def _cjk(s: str) -> List[str]:
    return re.findall(r"[\u4e00-\u9fff]", s)


def _words(s: str) -> List[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)


def _stem(w: str) -> str:
    w = w.lower().strip("'-")
    for suf in ("'s", "ies", "es", "s", "ed", "ing", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def _support_text(kb: KB, facts: List[Fact]) -> str:
    parts = []
    for f in facts:
        parts += [f.statement_zh, f.statement_en, f.value]
        for e in f.evidence_ids:
            ev = kb.evidence.get(e) or {}
            parts.append(ev.get("excerpt", ""))
            src = kb.sources.get(ev.get("source_id", "")) or {}
            parts += [src.get("published_at") or "", src.get("title") or "", src.get("org") or ""]
        b = kb.buildings.get(f.building_id) or {}
        parts += [b.get("name_zh", ""), b.get("name_en_short", ""), b.get("search_alias_en", "")]
    return "\n".join(parts)


DANGLING_ZH = re.compile(r"^(该|此|其|它|同时|此外|另外|还|又|并且|而且)|该文|该报道|该介绍|该书|该篇|此文|同文|上文|前文|此楼|该楼|该建筑|此建筑|该大楼|还称|又称|同时称|称其")
DANGLING_EN = re.compile(r"^(it|its|it's|this|that|these|those|they|their|the same|also|in addition|moreover|furthermore|additionally)\b"
                         r"|\bthe same (report|article|source|feature|text)\b", re.I)


def _names_building(kb: KB, text: str, facts: List[Fact], lang: str) -> bool:
    from .textnorm import norm
    t = norm(text)
    bids = {f.building_id for f in facts}
    names = []
    for bid in bids:
        b = kb.buildings.get(bid) or {}
        names += [b.get("name_zh", ""), b.get("name_en_short", ""), b.get("search_alias_en", "")]
    names += [alias for _n, bid, _l, alias in kb.aliases if bid in bids]
    return any(n and norm(n) in t for n in names)


def _wrong_language(kb: KB, text: str, question: str, lang: str) -> Optional[str]:
    """An English answer may carry Chinese characters only as a name or as the question wrote them."""
    if lang == "zh":
        return None
    known = set(_cjk(question + _all_names(kb)))
    return "not in English; write the whole sentence in English" if any(c not in known for c in _cjk(text)) else None


def check_sentence(kb: KB, text: str, facts: List[Fact], lang: str) -> Optional[str]:
    """None when the sentence is supported by the cited facts, else the reason it is not."""
    if not facts:
        return "cites no known fact"
    if not text.strip() or len(text) > 400:
        return "empty or too long"
    # every sentence must read on its own: no "the same report says / 该介绍还称 / 此楼"
    if (DANGLING_ZH if lang == "zh" else DANGLING_EN).search(text.strip()):
        return "refers back to a previous sentence instead of naming the source and building"
    if not _names_building(kb, text, facts, lang):
        return "does not name the building"
    support = _support_text(kb, facts)
    extra_nums = numbers_in(text) - numbers_in(support)
    if extra_nums:
        return f"numbers not in evidence: {sorted(extra_nums)}"
    for q in re.findall(r"[“\"]([^”\"]{2,80})[”\"]", text):
        if q not in support:
            return f"quoted text not in evidence: {q[:30]}"
    if lang == "zh":
        sup_chars = set(_cjk(support))
        novel = [c for c in _cjk(text) if c not in sup_chars and c not in ZH_FUNCTION]
        if len(novel) > 1:
            return f"wording not in the cited facts: {''.join(dict.fromkeys(novel))[:20]}"
        chars = _cjk(text)
        sup_bi = {support[i:i + 2] for i in range(len(support) - 1)}
        bigrams = [a + b for a, b in zip(chars, chars[1:])]
        if bigrams:
            covered = sum(1 for bg in bigrams if bg in sup_bi or (bg[0] in ZH_FUNCTION or bg[1] in ZH_FUNCTION))
            if covered / len(bigrams) < 0.8:
                return f"too little of the wording comes from the cited facts ({covered}/{len(bigrams)})"
    else:
        if len(_cjk(text)) > len(_words(text)):
            return "not in English; write the whole sentence in English"
        # the cited sources' own English names are supported wording too (numbers above still come from the evidence only)
        sup_stems = {_stem(w) for w in _words(support + " " + " ".join(_support_names(kb, f) for f in facts))}
        novel = []
        for i, w in enumerate(_words(text)):
            s = _stem(w)
            if s in EN_STOP or w.lower() in EN_STOP or s in sup_stems:
                continue
            if w[0].isupper() and i > 0:
                return f"name not in the cited facts: {w}"
            novel.append(w)
        if len(novel) > 2:
            return f"wording not in the cited facts: {', '.join(novel[:5])}"
    return None


def _keeps_content(kb: KB, fact: Fact, texts: List[str], lang: str) -> bool:
    """The rewording must still say what the fact says: its numbers, and most of its distinctive content
    (Chinese: the characters of its value; English: the content words of its reviewed statement, leaving out
    the names of the source and the building). A sentence that cites a fact but drops its content does not cover it."""
    joined = " ".join(texts)
    # a number the reviewed statement itself leaves out (a document number, say) is not asked of the rewording either
    if not numbers_in(fact.value) & numbers_in(fact.statement_zh if lang == "zh" else fact.statement_en) <= numbers_in(joined):
        return False
    if lang == "zh":
        core = [c for c in _cjk(fact.value) if c not in ZH_FUNCTION]
        if not core:
            return True
        have = set(_cjk(joined))
        return sum(1 for c in core if c in have) / len(core) >= 0.6
    names = _support_names(kb, fact)
    core = {_stem(w) for w in _words(fact.statement_en)} - {_stem(w) for w in _words(names)}
    core = {w for w in core if w not in EN_STOP and not w.isdigit() and len(w) > 2}
    if not core:
        return True
    have = {_stem(w) for w in _words(joined)}
    return len(core & have) / len(core) >= 0.5


def _support_names(kb: KB, fact: Fact) -> str:
    parts = []
    for eid in fact.evidence_ids:
        ev = kb.evidence.get(eid) or {}
        src = kb.sources.get(ev.get("source_id", "")) or {}
        if src:
            parts += [src.get("title") or "", src.get("title_en") or "", src.get("org") or "", src.get("platform") or ""]
    b = kb.buildings.get(fact.building_id) or {}
    parts += [b.get("name_zh", ""), b.get("name_en_short", ""), b.get("search_alias_en", ""), b.get("name_en", "") or ""]
    parts += ["report", "reports", "says", "say", "said", "records", "record", "describes", "calls", "feature", "according",
              "news", "daily", "net", "china", "changjiang", "wuhan", "hankou", "jiang'an", "jiangan", "list", "heritage"]
    return " ".join(parts)


# --------------------------------------------------------------------------- sentences that cite nothing

HEDGE_ZH = re.compile(r"据说|传说|相传|传闻|可能是|可能会|也许|大概|或许|估计|应该是|想必|似乎|恐怕")
HEDGE_EN = re.compile(r"\b(probably|perhaps|maybe|possibly|likely|reportedly|rumou?red|rumou?rs?|legends?|legendary|allegedly|"
                      r"supposedly|said to|might have|may have|must have)\b", re.I)
# a sentence without a source must refuse, correct, confirm or ask; it never asserts
NOTE_MARK_ZH = re.compile(r"没有|未|无法|无从|暂无|不作|不予|不符|不一致|不对|不是|并非|只收录|仅收录|一致|相符|符合|是的|哪|吗|？|\?")
NOTE_MARK_EN = re.compile(r"\b(no|not|none|nothing|cannot|unable|only|yes|correct|matches|match|consistent|which)\b|n't\b|\?", re.I)
CONFIRM_ZH = re.compile(r"一致|相符|符合|是的|没错|正确")
CONFIRM_EN = re.compile(r"\b(yes|correct|matches|consistent|right)\b", re.I)
DENY_ZH = re.compile(r"不符|不一致|不对|有误|不正确|并非|不是")
DENY_EN = re.compile(r"\b(does not match|doesn't match|do not match|don't match|incorrect|inaccurate|not correct|not right|is not|was not|isn't|wasn't)\b", re.I)
ZH_NUMERAL = re.compile(r"[〇零一二三四五六七八九十百千两]+[年层米岁月日号]|[〇零一二三四五六七八九十百千]{3,}")
# the vocabulary of talking about sources (not about history): what a refusal, correction or question is made of
META_ZH = set("暂无确切资料现有公开已收录记载来源出处依据可靠可查找到提及说明本导览不作推测猜测编造虚构无法确定判断说法与不符符合"
              "一致相符同相关信息内容细节问题方面关于没有未尚能可以请您你换问了解查询提供以下包括确认目前回答具体记录文献史料档案准确"
              "属实正确错误误哪栋座楼名字告诉只覆盖范围之内外地点建筑处想知道选择其中些清楚讲述涉及给出明确肯定说法情况"
              "江岸区老十里")
META_EN = set("""reliable information currently available public collected record recorded records mention mentions mentioned detail details
guide speculate speculation guess invent answer answers question questions known document documented documents confirm confirmed
cover covers covered include includes included only claim claims statement match matches consistent correct incorrect premise
say says anything something sure certain material materials list lists none nothing cannot unable does do did specific exact precise
particular we you your please name tell ask mean choose pick among ten one which reliably settle settled disagree differ give gives yes
evidence sourced here our this that sources source building buildings site sites jiang'an district old historic""".split())


def _all_names(kb: KB) -> str:
    parts = []
    for b in kb.buildings.values():
        parts += [b.get("name_zh", ""), b.get("name_en_short", ""), b.get("search_alias_en", "")]
    parts += [alias for _n, _bid, _l, alias in kb.aliases]
    return " ".join(parts)


# "Public records do not record X" is a claim about every source in the world; this guide can only say what the sources it
# collected do not record.
OVERCLAIM_ZH = re.compile(r"(现有|已有|目前的?)?(公开)?(资料|史料|文献|记录|记载)(中|里|上)?(都|均|并|也)?(没有|未|无)(记载|记录|提及|提到|说明)")
SCOPED_ZH = re.compile(r"收录|本导览(的|所用)?资料|已收集")
OVERCLAIM_EN = re.compile(r"\b(existing|available|public|historical)\b[\w\s]{0,20}\b(records?|sources?|documents?)\b[\w\s]{0,12}\b(do not|don't|does not|doesn't|never|fail to)\b", re.I)
SCOPED_EN = re.compile(r"\b(collected|gathered|in this guide|this guide's|(sources|records|materials) (here|used here))\b", re.I)

NO_RECORD_ZH = re.compile(r"(没有|未|无)[^，。；]{0,60}(记载|记录|提及|提到|说明|资料)")
NO_RECORD_EN = re.compile(r"\b(do not|don't|does not|doesn't)\s+(record|mention|say|state|give|document)|\bnothing on\b|\bno records?\b", re.I)


def check_note(kb: KB, text: str, question: str, lang: str) -> Optional[str]:
    """None when a sentence that cites no fact says nothing about history (a refusal, a correction, a confirmation or a
    clarifying question built from the question's own words and the guide's building names), else why it may not stand."""
    t = text.strip()
    if not t:
        return "empty"
    wrong = _wrong_language(kb, t, question, lang)
    if wrong:
        return wrong
    if len(t) > (90 if lang == "zh" else 260):
        return "too long for a sentence that cites no source"
    extra = numbers_in(t) - numbers_in(question) - {len(kb.buildings)}
    if extra:
        return f"numbers without a source: {sorted(extra)}"
    for m in ZH_NUMERAL.finditer(t):
        if m.group(0) not in question:
            return f"numbers without a source: {m.group(0)}"
    if re.search(r"[“”「」『』\"]", t):
        return "a quotation without a source"
    hm = (HEDGE_ZH if lang == "zh" else HEDGE_EN).search(t)
    if hm and hm.group(0).lower() not in question.lower():
        return f"speculative wording: {hm.group(0)}"
    if not (NOTE_MARK_ZH if lang == "zh" else NOTE_MARK_EN).search(t):
        return "states something without citing a fact; cite fact_ids or only refuse / correct / ask"
    if (OVERCLAIM_ZH if lang == "zh" else OVERCLAIM_EN).search(t) and not (SCOPED_ZH if lang == "zh" else SCOPED_EN).search(t):
        return "says no public source records it; say only what this guide's collected sources do not record"
    names = _all_names(kb)
    if lang == "zh":
        allowed = set(_cjk(question + names)) | META_ZH | ZH_FUNCTION
        novel = list(dict.fromkeys(c for c in _cjk(t) if c not in allowed))
        if len(novel) > 2:
            return f"says what neither the question nor the cited facts say: {''.join(novel)[:12]}"
    else:
        known = {_stem(w) for w in _words(question + " " + names)}
        novel = []
        for i, w in enumerate(_words(t)):
            s = _stem(w)
            if s in known or w.lower() in EN_STOP or s in EN_STOP or w.lower() in META_EN or s in META_EN:
                continue
            if w[0].isupper() and i > 0 and w != "I":
                return f"a name without a source: {w}"
            novel.append(w)
        if len(novel) > 3:
            return f"says what neither the question nor the cited facts say: {', '.join(novel[:5])}"
    return None


def _premise_check(kb: KB, note: str, question: str, cited: List[Fact], lang: str) -> Optional[str]:
    """A confirmation ("是的 / Yes, …") may only repeat what the cited facts say, never the question's own wording; a
    confirmation or correction of a number in the question must agree with the cited evidence."""
    deny = (DENY_ZH if lang == "zh" else DENY_EN).search(note)
    confirm = (CONFIRM_ZH if lang == "zh" else CONFIRM_EN).search(note)
    if confirm and not deny:
        if not cited:
            return "confirms something without citing a fact"
        sup = _support_text(kb, cited)
        if lang == "zh":
            have = set(_cjk(sup)) | META_ZH | ZH_FUNCTION
            novel = list(dict.fromkeys(c for c in _cjk(note) if c not in have))
        else:
            have = {_stem(w) for w in _words(sup)}
            novel = [w for w in _words(note) if _stem(w) not in have and w.lower() not in EN_STOP and _stem(w) not in EN_STOP
                     and w.lower() not in META_EN and _stem(w) not in META_EN]
        if novel:
            return f"confirms what the cited facts do not say: {''.join(novel)[:12] if lang == 'zh' else ', '.join(novel[:4])}"
    asked = numbers_in(question)
    if not asked or not cited:
        return None
    have = numbers_in(_support_text(kb, cited))
    if confirm and not deny and not asked <= have:
        return "confirms a number the cited sources do not give"
    if deny and asked <= have:
        return "calls the question wrong although the cited sources give the same number"
    return None


# --------------------------------------------------------------------------- writing and checking the answer

def _validate_answer_shape(allowed: List[str]):
    def v(obj: Any) -> dict:
        if not isinstance(obj, dict) or obj.get("status") not in ("direct", "unknown"):
            raise ValueError('status must be "direct" or "unknown"')
        if not isinstance(obj.get("sentences"), list) or not obj["sentences"]:
            raise ValueError("need a non-empty sentences list")
        out = []
        for s in obj["sentences"][:10]:
            if not isinstance(s, dict) or not isinstance(s.get("text"), str) or not isinstance(s.get("fact_ids", []), list):
                raise ValueError("each sentence needs text and fact_ids")
            ids = list(dict.fromkeys(i for i in s.get("fact_ids", []) if isinstance(i, str)))
            unknown = [i for i in ids if i not in allowed]
            if unknown:
                raise ValueError(f"unknown fact ids {unknown[:3]}; use only the ids listed")
            if s["text"].strip():
                out.append({"text": s["text"].strip(), "fact_ids": ids})
        if not out:
            raise ValueError("need a non-empty sentences list")
        return {"status": obj["status"], "sentences": out}
    return v


@dataclass
class _Checked:
    status: str
    sentences: List[dict]                     # {"text", "fact_ids", "problem"}
    problems: List[str] = field(default_factory=list)


def _split_refusal(sentences: List[dict], lang: str) -> List[dict]:
    """'暂无确切资料，现有资料未记载……' -> the required refusal sentence + the rest as its own sentence."""
    out = []
    for s in sentences:
        m = _REFUSAL_HEAD[lang].match(s["text"]) if not s["fact_ids"] else None
        if m:
            out.append({"text": REFUSAL[lang], "fact_ids": [], "refusal": True})
            rest = s["text"][m.end():].strip()
            if rest and len(rest.strip("，。,.；;:： ")) > 1:
                out.append({"text": rest[0].upper() + rest[1:] if lang == "en" else rest, "fact_ids": []})
        else:
            out.append(dict(s))
    return out


def _check(kb: KB, raw: dict, question: str, lang: str, candidates: Optional[List[Fact]] = None) -> _Checked:
    sentences = _split_refusal(raw["sentences"], lang)
    status = raw["status"]
    if any(s.get("refusal") for s in sentences):
        status = "unknown"
    cited_all = [kb.facts[x] for s in sentences for x in s["fact_ids"]]
    for s in sentences:
        s["problem"] = None
        if s.get("refusal"):
            continue
        if not s["fact_ids"]:
            s["problem"] = check_note(kb, s["text"], question, lang) or _premise_check(kb, s["text"], question, cited_all, lang)
            continue
        facts = [kb.facts[x] for x in s["fact_ids"]]
        why = check_sentence(kb, s["text"], facts, lang)
        if why:
            s["problem"] = why
            continue
        # a citation whose content the sentence does not carry does not support it
        kept = [f for f in facts if _keeps_content(kb, f, [s["text"]], lang)]
        if not kept:
            s["problem"] = "cites facts but does not say what they say"
        elif len(kept) < len(facts):
            why = check_sentence(kb, s["text"], kept, lang)
            if why:
                s["problem"] = "cites facts but does not say what they say"
            else:
                s["fact_ids"] = [f.id for f in kept]
    # where the sources disagree, citing one of them alone would hide the others
    dis = disagreements(candidates or [])
    cited_ok = {x for s in sentences if not s["problem"] for x in s["fact_ids"]}
    for s in sentences:
        if s["problem"] or not s["fact_ids"]:
            continue
        missing = sorted({o for x in s["fact_ids"] for o in dis.get(x, []) if o not in cited_ok})
        if missing:
            s["problem"] = f"cites one of several sources that disagree; also cite {', '.join(missing)} or refuse"
    # sources that disagree are records: a refusal that shows them may not say there is none
    cited_ok = {x for s in sentences if not s["problem"] for x in s["fact_ids"]}
    if status == "unknown" and any(o in cited_ok for x in cited_ok for o in dis.get(x, [])):
        for s in sentences:
            if not s["problem"] and not s["fact_ids"] and not s.get("refusal") and (NO_RECORD_ZH if lang == "zh" else NO_RECORD_EN).search(s["text"]):
                s["problem"] = "says there is no record, but the cited sources do record it and disagree; say that they disagree"
    problems = [f"第{i}句“{s['text'][:40]}”：{s['problem']}" for i, s in enumerate(sentences, 1) if s["problem"]]
    return _Checked(status, sentences, problems)


def disagreements(facts: List[Fact]) -> Dict[str, List[str]]:
    """fact id -> ids of facts on the same building and single-valued attribute that give a different value."""
    from .retrieval import SINGLE_VALUED
    out: Dict[str, List[str]] = {}
    for f in facts:
        if f.attribute not in SINGLE_VALUED:
            continue
        v = re.sub(r"\s", "", f.value)
        others = [g.id for g in facts if g.building_id == f.building_id and g.attribute == f.attribute and re.sub(r"\s", "", g.value) != v]
        if others:
            out[f.id] = others
    return out


def _facts_block(kb: KB, facts: List[Fact], lang: str) -> str:
    dis = disagreements(facts)
    lines = []
    for f in facts:
        b = kb.buildings[f.building_id]
        line = (f"- id: {f.id}\n  楼: {b['name_zh'] if lang == 'zh' else b['name_en_short']}\n"
                f"  陈述: {f.statement_zh if lang == 'zh' else f.statement_en}")
        if f.id in dis:
            line += f"\n  注意：与 {', '.join(dis[f.id])} 的记载不一致"
        lines.append(line)
    return "\n".join(lines) if lines else "（没有任何事实）"


def write_answer(kb: KB, question: str, rewritten: str, lang: str, facts: List[Fact], note: str, history: List[dict],
                 request_id: str, conversation_id: Optional[str], deadline: Optional[float]) -> Tuple[_Checked, dict, List[llm.ChatResult]]:
    """The model's answer, checked sentence by sentence (one repair round for the sentences that fail)."""
    system = ANSWER_SYSTEM.format(refusal=REFUSAL[lang], no_record=NO_RECORD[lang], out_of_scope=OUT_OF_SCOPE[lang], disagree=DISAGREE[lang], lang_name="中文" if lang == "zh" else "英文（English）")
    parts = [f"游客的问题：{question}"]
    if rewritten and rewritten != question:
        parts.append(f"（理解为：{rewritten}）")
    if history:
        parts.append("上文：\n" + _history_lines(kb, history))
    if note:
        parts.append(note)
    parts.append("事实（只能用这些）：\n" + _facts_block(kb, facts, lang))
    msgs = [{"role": "user", "content": "\n".join(parts)}]
    validate = _validate_answer_shape([f.id for f in facts])
    raw, calls = llm.chat_json(msgs, system=system, validate=validate, purpose="answer", request_id=request_id,
                               max_tokens=900, conversation_id=conversation_id, deadline=deadline)
    checked = _check(kb, raw, question, lang, facts)
    info: Dict[str, Any] = {"status": "ok", "modelStatus": raw["status"], "repaired": False, "dropped": []}
    if checked.problems and (deadline is None or deadline - time.monotonic() > 6):
        feedback = ("下面这些句子没有通过出处核对：\n" + "\n".join(checked.problems) +
                    "\n有 fact_ids 的句子请沿用所引事实的原话，并写出楼名和出处；不带 fact_ids 的句子只能拒答、指出说法与资料不符或确认，"
                    f"只用问题里的原词和“{NO_RECORD[lang]}”“{DISAGREE[lang]}”或“{OUT_OF_SCOPE[lang]}”这类说法，不能含任何年份、引号、人名或史实。"
                    "改不好的句子直接删掉。请输出修改后的完整 JSON。")
        try:
            raw2, calls2 = llm.chat_json(msgs + [{"role": "assistant", "content": calls[-1].text[:3000]}, {"role": "user", "content": feedback}],
                                         system=system, validate=validate, purpose="answer:recheck", request_id=request_id,
                                         max_tokens=900, conversation_id=conversation_id, deadline=deadline)
            calls += calls2
            info["repaired"] = True
            info["firstProblems"] = checked.problems[:6]
            checked = _check(kb, raw2, question, lang, facts)
            info["modelStatus"] = raw2["status"]
        except llm.LLMError as e:
            info["repairFailed"] = e.category
    info["dropped"] = [{"text": s["text"][:200], "reason": s["problem"]} for s in checked.sentences if s["problem"]]
    return checked, info, calls


def _assemble(kb: KB, checked: _Checked, lang: str, question: str, building_id: Optional[str]) -> Optional[Composed]:
    """Claims from the sentences that passed; None when a direct answer has no supported sentence left."""
    good = [s for s in checked.sentences if not s["problem"]]
    status = checked.status
    cited = [kb.facts[x] for s in good for x in s["fact_ids"]]
    if status == "direct" and not any(s["fact_ids"] for s in good):
        return None
    if status == "unknown":
        good = [s for s in good if not s.get("refusal")]
        good.insert(0, {"text": REFUSAL[lang], "fact_ids": [], "refusal": True})
    citer = Citer(kb)
    claims: List[Claim] = []
    for s in good:
        if s["fact_ids"]:
            ms = sorted({m for x in s["fact_ids"] for m in citer.cite(kb.facts[x])})
            claims.append(Claim("generated", s["text"], s["fact_ids"][0], ms, fact_ids=list(s["fact_ids"])))
        else:
            claims.append(Claim("note", s["text"]))
    sugg = suggestions(kb, building_id, lang, exclude=[f.id for f in cited]) if building_id else []
    return Composed(status, lang, claims, citer.citations, suggestions=sugg, reason=f"model:{status}", question=question)


@dataclass
class ModelAnswer:
    composed: Optional[Composed]          # None: nothing releasable; the rule path answers instead
    retrieval: dict
    building_id: Optional[str]            # the building the conversation is about after this turn
    context_reset: bool
    nlu: dict
    compose: Optional[dict]
    calls: List[llm.ChatResult]


def _clarify(kb: KB, text: str, question: str, lang: str, options: List[str], key: str) -> Composed:
    t = (text or "").strip()
    if not t or check_note(kb, t, question, lang) or not t.endswith(("？", "?")):
        t = T[key][lang]          # the model gave no usable question: the fixed wording asks instead
    opts = [{"building_id": b, "name": kb.buildings[b]["name_zh"] if lang == "zh" else kb.buildings[b]["name_en_short"]} for b in options]
    return Composed("clarify", lang, [Claim("note", t)], [], clarify_options=opts, reason="model:clarify", question=question)


# the answer for the building the visitor is standing at is written while the model reads the question; it is used only
# when that reading names the same building (otherwise it is discarded and the answer is written for the right one)
_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="saig-answer")


def answer_question(kb: KB, *, question: str, lang: str, request_building: Optional[str], context_building: Optional[str],
                    focus_building: Optional[str], history: List[dict], request_id: str, conversation_id: Optional[str],
                    t_start: float, budget: float) -> ModelAnswer:
    """The model path. composed is None when the gateway failed or nothing could be released (see nlu / compose status)."""
    calls: List[llm.ChatResult] = []
    base = request_building or context_building
    reset = bool(request_building and context_building and request_building != context_building)
    retrieval: Dict[str, Any] = {"lang": lang, "engine": "saig", "building_id": None, "building_source": None, "buildings": [],
                                 "ambiguous": [], "out_of_scope": None, "rewritten": "", "candidate_fact_ids": [], "fact_ids": [],
                                 "related_fact_ids": [], "context_reset": False, "reason": "", "evidence_candidates": []}
    early: Optional[Future] = None
    discarded = None
    if focus_building:
        nlu: Dict[str, Any] = {"status": "skipped:clarified"}
        buildings, source, other, rewritten = [focus_building], "clarified", "", ""
    else:
        if base:
            early = _POOL.submit(write_answer, kb, question, "", lang, kb.facts_by_building.get(base, []), "",
                                 [] if reset else history, request_id, conversation_id, t_start + budget)
        try:
            hint, res = resolve(kb, question, request_building, None if reset else context_building, [] if reset else history,
                                request_id, conversation_id, deadline=t_start + min(14.0, budget * 0.6))
        except llm.LLMError as e:
            return ModelAnswer(None, retrieval, base, reset, {"status": f"fallback:{e.category}"}, None, calls)
        calls += res
        nlu = {"status": "ok", "hint": hint}
        ids, other, rewritten = hint["building_ids"], hint["other_site"], hint["rewritten"]
        retrieval["rewritten"] = rewritten
        if hint["ambiguous"] and base in ids:
            buildings, source = [base], ("request" if request_building else "context")
        elif hint["ambiguous"] and len(ids) > 1:
            retrieval.update(ambiguous=ids, reason="model:ambiguous")
            return ModelAnswer(_clarify(kb, hint["clarify"], question, lang, ids, "clarify_many"), retrieval, base, reset, nlu, None, calls)
        elif ids:
            buildings, source = ids[:3], "nlu"
        elif other:
            buildings, source = [], None
        elif base:
            buildings, source = [base], ("request" if request_building else "context")
        else:
            retrieval["reason"] = "model:no_building"
            return ModelAnswer(_clarify(kb, hint["clarify"], question, lang, list(kb.buildings), "clarify_none"), retrieval, None, reset,
                               nlu, None, calls)
        if early is not None and buildings != [base]:
            # the question is about another building: that answer is not used (its gateway call is still logged in llm_calls)
            early, discarded = None, base
    single = buildings[0] if len(buildings) == 1 else None
    if single and base and single != base:
        reset = True
    facts = [f for b in buildings for f in kb.facts_by_building.get(b, [])]
    note = f"（问题问的是本导览没有收录的地点或范围：{other}。本导览只收录江岸区 10 栋老建筑，没有关于它的事实。）" if other and not buildings else ""
    retrieval.update(building_id=single, building_source=source, buildings=buildings, out_of_scope=(other or None) if not buildings else None,
                     candidate_fact_ids=[f.id for f in facts], context_reset=reset)
    try:
        if early is not None:
            checked, info, res = early.result()
            info["written"] = "while reading the question"
        else:
            checked, info, res = write_answer(kb, question, rewritten, lang, facts, note, [] if reset else history, request_id,
                                              conversation_id, t_start + budget)
    except llm.LLMError as e:
        return ModelAnswer(None, retrieval, base, reset, nlu, {"status": f"fallback:{e.category}"}, calls)
    calls += res
    if discarded:
        info["discardedEarlyAnswer"] = discarded
    composed = _assemble(kb, checked, lang, question, single)
    cited = sorted({x for s in checked.sentences if not s["problem"] for x in s["fact_ids"]})
    retrieval.update(fact_ids=cited, reason=f"model:{composed.status}" if composed else "model:no_supported_sentence",
                     evidence_candidates=sorted({e for x in cited for e in kb.facts[x].evidence_ids}))
    if composed is None:
        info["status"] = "fallback:validation_failed"
    return ModelAnswer(composed, retrieval, single or base, reset, nlu, info, calls)
