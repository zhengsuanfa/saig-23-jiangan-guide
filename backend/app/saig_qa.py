"""SAIG path for question answering. The model never decides what is true or whether to refuse.

1. Question understanding (`understand`): the model rewrites the question and returns a closed-vocabulary JSON
   object (building ids from the knowledge base, one slot name from a fixed list, follow-up / speculation flags).
   Retrieval uses these hints only where its own rules found nothing (no building named, no slot cue); refusal
   signals read from the original question (over-specific details, private life, invention, ranking words, false
   premises) are never removed by the model, and the model's speculation flag can only add a refusal.
2. Constrained wording (`rephrase`): for a direct answer only, the model gets the retrieved facts (fact id, reviewed
   statement, verbatim excerpt) and returns sentences that each cite fact ids. Each sentence is checked against the
   cited facts (`check_sentence`): known fact ids only, no number, quoted span or proper noun that is not in the
   cited statements/excerpts, and nearly all of its wording drawn from them. Failing sentences are dropped; if what
   is left no longer covers every fact, the whole answer falls back to the reviewed template sentences.
Whatever happens, the response says which path produced it (`generation.path`).
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import llm
from .compose import Claim, Composed
from .kb import KB, Fact
from .textnorm import numbers_in

SLOTS = {
    "address": "地址、在哪条街 / address", "protection_level": "文物保护级别 / heritage protection level",
    "listed_year": "公布为文物保护单位的年份 / year listed", "completion_year": "建成/竣工年份 / completion year",
    "start_year": "始建/开工年份 / construction start year", "floors": "层数 / number of floors",
    "height": "高度（米） / height", "structure": "结构与材料 / structure or materials", "style": "建筑风格 / architectural style",
    "builder": "建造者、业主、出资人、承建营造厂 / who built or owned it", "architect": "设计者、设计洋行 / architect",
    "original_use": "原来/最初的用途、经营什么 / original use or business", "current_use": "现在的用途 / current use",
    "later_use": "后来（如1949年后）的用途 / later uses", "name": "曾用名、别名、改名 / former or other names",
    "renovation": "修缮、改造 / restoration", "residents": "谁住过、入住过 / residents or guests",
    "heritage_titles": "其他保护身份 / other heritage titles", "national_listing": "全国重点文物保护单位公布情况 / national listing",
    "collections": "收藏 / collections", "layout": "内部布局 / interior layout", "shape": "形制、外形 / shape",
}
EXTRA = {"overview": "请介绍这栋楼（概览） / overview", "other": "以上都不是 / none of the above"}

NLU_SYSTEM = """你是“江岸听街”老建筑导览的问题解析器。你只做结构化解析，绝不回答问题，绝不补充任何史实、年份、人名或出处。
已知建筑（id：中文名 / 英文名 / 常见别名）：
{buildings}
可选槽位（slot：含义）：
{slots}
规则：
- building_ids：问题明确指向的建筑 id（可识别错别字、拼音、英文旧称、简称、代词指向上文建筑）；无法确定就给空数组；同时提到多栋就都列出。只能用上面的 id。
- slot：问题在问哪个槽位，只能从上面选；问的内容不在列表里就给 "other"；只是让介绍一下就给 "overview"。
- also_slots：问题同时问到的其他槽位（可为空）。
- is_followup：问题依赖上文（如“那它后来呢”“它是谁设计的”）为 true。
- asks_speculation：要求编故事、猜测、传说、闹鬼、人物私生活或精确到时分的细节时为 true。
- rewritten：把问题改写成一句规范的中文问句，用上面的中文楼名，不得加入问题里没有的信息。
只输出 JSON 对象：{{"building_ids": [], "slot": "", "also_slots": [], "is_followup": false, "asks_speculation": false, "rewritten": ""}}"""

GEN_SYSTEM = """你是“江岸听街”导览的讲解员。你只能用下面给出的“事实”来组织回答，把它们改写成自然、简洁、适合朗读的{lang_name}。
硬性规则：
1. 每句话只能复述所引事实里已有的内容；不得增加任何新的年份、数字、人名、机构、地名、评价或推测。
2. 每句话必须保留出处说法（如“据……记载/报道称”），并在 fact_ids 里列出它依据的事实 id（可以合并多条）。
3. 每条事实都必须被至少一句话引用；不要回答事实以外的内容，不要寒暄，不要提问。
4. 引号里的原文必须一字不差。
5. 每句话都必须能单独读懂：句中写出楼名和出处名称；不要用“该文、该报道、该介绍、此楼、该楼、其、它、同时称、还称、The same report、It”这类指代上一句的说法。
6. 用{lang_name}输出。
只输出 JSON 对象：{{"sentences": [{{"text": "...", "fact_ids": ["..."]}}]}}"""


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
            raise ValueError("building_ids must be a list of known ids")
        slot = obj.get("slot", "other")
        if slot not in SLOTS and slot not in EXTRA:
            raise ValueError(f"unknown slot {slot!r}")
        also = obj.get("also_slots", []) or []
        if not isinstance(also, list) or any(a not in SLOTS for a in also):
            raise ValueError("also_slots must be slots from the list")
        for k in ("is_followup", "asks_speculation"):
            if not isinstance(obj.get(k, False), bool):
                raise ValueError(f"{k} must be boolean")
        rw = obj.get("rewritten", "")
        if not isinstance(rw, str) or len(rw) > 200:
            raise ValueError("rewritten must be a short string")
        return {"building_ids": list(dict.fromkeys(ids)), "slot": slot, "also_slots": [a for a in also if a != slot][:2],
                "is_followup": bool(obj.get("is_followup", False)), "asks_speculation": bool(obj.get("asks_speculation", False)),
                "rewritten": rw}
    return v


def understand(kb: KB, question: str, context_building: Optional[str], last_attribute: Optional[str],
               request_id: str, conversation_id: Optional[str], deadline: Optional[float] = None) -> Tuple[dict, List[llm.ChatResult]]:
    system = NLU_SYSTEM.format(buildings=_buildings_block(kb),
                               slots="\n".join(f"- {k}：{v}" for k, v in {**SLOTS, **EXTRA}.items()))
    ctx = "无"
    if context_building:
        ctx = f"上文在讲 {context_building}（{kb.buildings[context_building]['name_zh']}）" + (f"，上一问的槽位是 {last_attribute}" if last_attribute else "")
    msgs = [{"role": "user", "content": f"上文：{ctx}\n问题：{question}"}]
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
        sup_stems = {_stem(w) for w in _words(support)}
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
    if not numbers_in(fact.value) <= numbers_in(joined):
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


def _validate_gen(allowed: List[str]):
    def v(obj: Any) -> List[dict]:
        if not isinstance(obj, dict) or not isinstance(obj.get("sentences"), list) or not obj["sentences"]:
            raise ValueError("need a non-empty sentences list")
        out = []
        for s in obj["sentences"][:12]:
            if not isinstance(s, dict) or not isinstance(s.get("text"), str) or not isinstance(s.get("fact_ids"), list):
                raise ValueError("each sentence needs text and fact_ids")
            ids = [i for i in s["fact_ids"] if isinstance(i, str)]
            unknown = [i for i in ids if i not in allowed]
            if unknown:
                raise ValueError(f"unknown fact ids {unknown[:3]}; use only {allowed}")
            out.append({"text": s["text"].strip(), "fact_ids": ids})
        return out
    return v


def rephrase(kb: KB, composed: Composed, question: str, request_id: str, conversation_id: Optional[str],
             deadline: Optional[float] = None) -> Tuple[Composed, dict]:
    """Return (composed, info). composed is the original when the model output cannot be used."""
    info: Dict[str, Any] = {"status": "not_needed", "dropped": [], "calls": []}
    if composed.status != "direct":
        return composed, info
    # the leading run of fact sentences is reworded; template connectors before it and anything after it stay as they are
    i = 0
    while i < len(composed.claims) and composed.claims[i].kind != "fact":
        i += 1
    j = i
    while j < len(composed.claims) and composed.claims[j].kind == "fact":
        j += 1
    block = composed.claims[i:j]
    if not block:
        return composed, info
    facts = [kb.facts[c.fact_id] for c in block if c.fact_id in kb.facts]
    lang = composed.language
    fact_lines = []
    for f in facts:
        ex = " / ".join((kb.evidence.get(e) or {}).get("excerpt", "") for e in f.evidence_ids)
        fact_lines.append(f"- id: {f.id}\n  陈述: {f.statement_zh if lang == 'zh' else f.statement_en}\n  原文摘录: {ex}")
    system = GEN_SYSTEM.format(lang_name="中文" if lang == "zh" else "英文（English）")
    msgs = [{"role": "user", "content": f"游客的问题：{question}\n事实：\n" + "\n".join(fact_lines)}]
    try:
        sentences, results = llm.chat_json(msgs, system=system, validate=_validate_gen([f.id for f in facts]), purpose="compose",
                                           request_id=request_id, max_tokens=700, conversation_id=conversation_id, deadline=deadline)
    except llm.LLMError as e:
        info["status"] = f"fallback:{e.category}"
        return composed, info
    info["calls"] = results
    markers_of = {c.fact_id: c.markers for c in block}
    kept: List[Claim] = []
    for s in sentences:
        cited = [kb.facts[x] for x in s["fact_ids"]]
        why = check_sentence(kb, s["text"], cited, lang)
        if why:
            info["dropped"].append({"text": s["text"][:200], "reason": why})
            continue
        ms = sorted({m for x in s["fact_ids"] for m in markers_of.get(x, [])})
        kept.append(Claim("generated", s["text"], s["fact_ids"][0], ms, fact_ids=list(s["fact_ids"])))
    covered = {x for c in kept for x in c.fact_ids if _keeps_content(kb, kb.facts[x], [k.text for k in kept if x in k.fact_ids], lang)}
    if not kept or not {f.id for f in facts} <= covered:
        lost = sorted({f.id for f in facts} - covered)
        info["status"] = "fallback:validation_failed"
        info["lostContent"] = lost[:6]
        return composed, info
    info["status"] = "ok"
    new = Composed(composed.status, lang, composed.claims[:i] + kept + composed.claims[j:], composed.citations,
                   clarify_options=composed.clarify_options, suggestions=composed.suggestions, reason=composed.reason)
    return new, info
