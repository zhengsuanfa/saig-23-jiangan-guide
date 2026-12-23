"""Answer composition, kept separate from retrieval, plus a validator that refuses to release any
sentence that cannot be traced to a fact id, an evidence id and a verbatim excerpt.

Fact sentences are the reviewed statement of the fact (Chinese or its same-id English translation);
connective sentences come from the fixed templates below and carry no historical claim."""
from __future__ import annotations

import re

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .kb import KB, Fact
from .retrieval import Retrieval
from .textnorm import numbers_in

T = {
    "unknown": {"zh": "暂无确切资料。", "en": "No reliable information is currently available."},
    "unknown_attr": {"zh": "本导览收录的公开资料里没有{name}{label}的记载。", "en": "The public sources collected here do not record {label} for {name}."},
    "unknown_generic": {"zh": "本导览收录的公开资料里没有这一细节的记载，不作推测。", "en": "The public sources collected here do not record this detail, and this guide does not speculate."},
    "unknown_topic": {"zh": "本导览收录的公开资料里没有{topic}的记载，不作推测。", "en": "The public sources collected here do not record {topic}, and this guide does not speculate."},
    "unknown_no_attr": {"zh": "这个问题在已收录的资料里找不到可靠依据，本导览不作推测。", "en": "Nothing in the collected sources answers this reliably, and this guide does not speculate."},
    "superlative": {"zh": "现有资料没有作出“{word}”这样的判断。", "en": "The sources make no claim about being the “{word}”."},
    "superlative_note": {"zh": "现有资料没有作出“{word}”这样的判断；资料原文记载如下：", "en": "The sources make no claim that it is the “{word}”; here is what they do record:"},
    "related": {"zh": "有出处可查的相关资料：", "en": "Related information that is sourced:"},
    "conflict": {"zh": "不同资料的记载不一致，暂无法确定：", "en": "The sources disagree, so this cannot be settled:"},
    "premise_wrong": {"zh": "这个说法与资料不符。", "en": "That does not match the sources."},
    "premise_yes": {"zh": "是的。", "en": "Yes."},
    "era_note": {"zh": "另：文物保护名录“时代/年代”栏的记载与此不同：", "en": "Note: the period column of the heritage lists gives a different year:"},
    "premise_differs": {"zh": "不同资料对此记载不一，分别如下：", "en": "The sources give different years for this:"},
    "level_not": {"zh": "不是{x}。", "en": "No, it is not {x}-level."},
    "clarify_many": {"zh": "你想问的是哪一栋？", "en": "Which building do you mean?"},
    "clarify_none": {"zh": "你想问哪一栋楼？请在问题里说出楼名，或先在目录中选择一栋。", "en": "Which building are you asking about? Name it in your question or pick one from the list first."},
    "out_of_scope": {"zh": "暂无确切资料。本导览目前只收录 10 栋建筑，不包括“{name}”。", "en": "No reliable information is currently available. This guide covers 10 buildings only, and “{name}” is not one of them."},
    "switched": {"zh": "（已切换到{name}，之前的上下文已清空。）", "en": "(Switched to {name}; the previous context was cleared.)"},
}
LABELS = {
    "completion_year": ("建成年份", "a completion year"), "start_year": ("始建年份", "a construction start year"),
    "architect": ("设计者", "an architect or designer"), "builder": ("建造者", "who built it"), "floors": ("层数", "the number of floors"),
    "style": ("建筑风格", "the architectural style"), "structure": ("结构与材料", "the structure or materials"),
    "original_use": ("原始用途", "the original use"), "current_use": ("现状用途", "the current use"),
    "heritage_titles": ("其他保护身份", "other heritage titles"), "shape": ("形制", "the shape"), "layout": ("内部布局", "the interior layout"),
    "two_parts": ("组成部分", "its parts"), "bricks": ("用砖数量", "the number of bricks"), "wall_thickness": ("墙体厚度", "the wall thickness"),
    "renovation": ("修缮情况", "restoration work"), "cluster": ("所属建筑群", "a building group"), "name": ("曾用名或别名", "other or former names"),
    "person": ("相关人物", "the person involved"), "address": ("地址", "an address"), "protection_level": ("保护级别", "a protection level"),
    "listed_year": ("公布时间", "an announcement year"), "national_listing": ("全国重点文物保护单位公布情况", "a national-level listing"),
    "provincial_listing": ("省级文物保护单位批次", "a provincial listing batch"), "collections": ("收藏情况", "collections"), "era_column": ("名录时代栏", "a period entry"), "superlative": ("这类判断", "such a claim"),
    "reason": ("相关原因", "the reason behind this"),
    "height": ("高度", "the height"), "later_use": ("后来的用途", "later uses"), "residents": ("入住或居住过的人物", "any residents or guests"), "concession": ("所在租界", "which concession it stood in"),
}
TOPICS = {
    "exact_time": ("精确到时、分的时间", "times precise to the hour or minute"),
    "exact_date": ("精确到日的日期", "an exact day-level date"),
    "first_detail": ("“第一扇窗、第一位住户”这类细节", "“first window / first resident” details like this"),
    "ghost": ("灵异传闻", "ghost stories"),
    "gossip": ("传闻、轶事或人物私生活", "legends, rumours or anyone's private life"),
    "invent": ("可供推测或虚构的依据", "anything that would justify guessing or inventing an answer"),
}
LEVEL_EN = {"国家级": "national", "省级": "provincial", "市级": "municipal"}


@dataclass
class Claim:
    kind: str                 # fact | connector | generated (SAIG wording of cited facts, checked sentence by sentence)
    text: str
    fact_id: Optional[str] = None
    markers: List[int] = field(default_factory=list)
    fact_ids: List[str] = field(default_factory=list)


@dataclass
class Composed:
    status: str
    language: str
    claims: List[Claim]
    citations: List[dict]
    clarify_options: List[dict] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    reason: str = ""
    question: str = ""        # the visitor's question: sentences that cite nothing are checked against it

    @property
    def answer(self) -> str:
        parts = []
        for c in self.claims:
            parts.append(c.text + "".join(f"[{m}]" for m in c.markers))
        sep = "" if self.language == "zh" else " "
        return sep.join(parts).strip()


class ValidationError(Exception):
    pass


def _name(kb: KB, bid: str, lang: str) -> str:
    b = kb.buildings[bid]
    return b["name_zh"] if lang == "zh" else b["name_en_short"]


def _covered(f: Fact, kept: List[Fact], lang: str) -> bool:
    for k in kept:
        # fact ids are shared by both languages, so the Chinese statement decides for both
        if set(f.evidence_ids) <= set(k.evidence_ids) and f.value and f.value in k.statement_zh:
            return True
    return False


class Citer:
    """Numbers citations [1], [2] … by evidence item, in the order the answer first cites them."""

    def __init__(self, kb: KB):
        self.kb = kb
        self.citations: List[dict] = []
        self.marker_of: Dict[str, int] = {}

    def cite(self, f: Fact) -> List[int]:
        ms = []
        for eid in f.evidence_ids:
            if eid not in self.marker_of:
                ev = self.kb.evidence[eid]
                self.marker_of[eid] = len(self.marker_of) + 1
                src = self.kb.sources[ev["source_id"]]
                self.citations.append({"id": self.marker_of[eid], "fact_id": f.id, "evidence_id": eid, "source_id": src["id"],
                                       "title": src["title"], "org": src["org"], "platform": src["platform"], "url": src["url"],
                                       "published_at": src["published_at"], "locator": ev["locator"], "excerpt": ev["excerpt"],
                                       "verified_at": ev["verified_at"], "verify_ok": ev["verify_ok"]})
            ms.append(self.marker_of[eid])
        return ms


def compose(kb: KB, r: Retrieval) -> Composed:
    lang = r.lang
    claims: List[Claim] = []
    citations: List[dict] = []
    marker_of: Dict[str, int] = {}

    def cite(f: Fact) -> List[int]:
        ms = []
        for eid in f.evidence_ids:
            ev = kb.evidence[eid]
            key = eid
            if key not in marker_of:
                marker_of[key] = len(marker_of) + 1
                src = kb.sources[ev["source_id"]]
                citations.append({"id": marker_of[key], "fact_id": f.id, "evidence_id": eid, "source_id": src["id"],
                                  "title": src["title"], "org": src["org"], "platform": src["platform"], "url": src["url"],
                                  "published_at": src["published_at"], "locator": ev["locator"], "excerpt": ev["excerpt"],
                                  "verified_at": ev["verified_at"], "verify_ok": ev["verify_ok"]})
            ms.append(marker_of[key])
        return ms

    def fact_claim(f: Fact) -> Claim:
        return Claim("fact", f.statement_zh if lang == "zh" else f.statement_en, f.id, cite(f))

    def conn(key: str, **kw) -> Claim:
        return Claim("connector", T[key][lang].format(**kw))

    sugg = suggestions(kb, r.building_id, lang, exclude=[f.id for f in r.facts]) if r.building_id else []

    if r.out_of_scope:
        claims.append(conn("out_of_scope", name=r.out_of_scope))
        return Composed("unknown", lang, claims, citations, suggestions=[], reason=r.reason)
    if r.ambiguous:
        claims.append(conn("clarify_many"))
        opts = [{"building_id": b, "name": _name(kb, b, lang)} for b in r.ambiguous]
        return Composed("clarify", lang, claims, citations, clarify_options=opts, reason=r.reason)
    if not r.building_id:
        claims.append(conn("clarify_none"))
        opts = [{"building_id": b, "name": _name(kb, b, lang)} for b in kb.buildings]
        return Composed("clarify", lang, claims, citations, clarify_options=opts, reason=r.reason)

    name = _name(kb, r.building_id, lang)
    if r.overspecific:
        claims.append(conn("unknown"))
        zh_t, en_t = TOPICS.get(r.overspecific, ("这一细节", "this detail"))
        claims.append(conn("unknown_topic", topic=zh_t if lang == "zh" else en_t))
        return Composed("unknown", lang, claims, citations, suggestions=sugg, reason=r.reason)

    if r.conflicts:
        claims.append(conn("unknown"))
        claims.append(conn("conflict"))
        for group in r.conflicts:
            for f in group:
                claims.append(fact_claim(f))
        if r.facts:
            claims.append(conn("related"))
            for f in r.facts:
                claims.append(fact_claim(f))
        return Composed("unknown", lang, claims, citations, suggestions=sugg, reason="conflict")
    if r.facts:
        # premise checks (wrong year / wrong level) before the sourced facts
        extra_facts: List[Fact] = []
        levels = [f for f in r.facts if f.attribute == "protection_level"]
        if levels and len(r.premise_levels) == 1:
            asked = next(iter(r.premise_levels))
            if asked != levels[0].value:
                claims.append(conn("level_not", x=asked if lang == "zh" else LEVEL_EN[asked]))
            else:
                claims.append(conn("premise_yes"))
        addr = [f for f in r.facts if f.attribute in ("address", "location_desc")]
        if r.premise_address and addr:
            stated = re.sub(r"\s", "", r.premise_address)
            nums = numbers_in(stated)
            same = any(stated in re.sub(r"\s", "", f.value) for f in addr) or (
                lang == "en" and nums and any(nums <= numbers_in(f.value) for f in addr))
            claims.append(conn("premise_yes" if same else "premise_wrong"))
        year_facts = [f for f in r.facts if f.answer_type == "year" and f.attribute in ("completion_year", "start_year", "listed_year")]
        if r.premise_years and year_facts:
            fact_years = set()
            for f in year_facts:
                fact_years |= numbers_in(f.value)
            asked_attr = r.attributes[0][0] if r.attributes else None
            primary = [f for f in year_facts if f.attribute == asked_attr] or year_facts
            primary_years = set()
            for f in primary:
                primary_years |= numbers_in(f.value)
            if not (r.premise_years & primary_years):
                # the stated year may still appear in another source for this building: then the sources differ
                alt = [f for f in kb.facts_by_building.get(r.building_id, [])
                       if f.attribute in ("national_listing", "provincial_listing", "listed_year", "completion_year", "start_year", "era_column")
                       and f not in r.facts and r.premise_years & (numbers_in(f.value) | numbers_in(f.statement_zh))]
                if alt:
                    claims.append(conn("premise_differs"))
                    extra_facts = alt
                else:
                    claims.append(conn("premise_wrong"))
            elif r.premise_years <= primary_years:
                claims.append(conn("premise_yes"))
        if r.superlative_unsupported and r.superlative:
            claims.append(conn("superlative_note", word=r.superlative))
        kept: List[Fact] = []
        for f in r.facts + extra_facts:
            if _covered(f, kept, lang):
                continue          # same excerpt, and its content is already said by a fact in this answer
            kept.append(f)
            claims.append(fact_claim(f))
        # a built/completed year from reports: show the heritage lists' period column when it gives another year
        built = [f for f in r.facts if f.attribute in ("completion_year", "start_year")]
        if built and not r.premise_years:
            said = set()
            for f in built:
                said |= {y for y in numbers_in(f.value + f.statement_zh) if 1000 < y < 2100}
            shown = {f.id for f in r.facts + extra_facts}
            eras = [f for f in kb.facts_by_building.get(r.building_id, []) if f.attribute == "era_column" and f.id not in shown
                    and {y for y in numbers_in(f.value) if 1000 < y < 2100} and not ({y for y in numbers_in(f.value)} & said)]
            if eras:
                claims.append(conn("era_note"))
                for f in eras:
                    claims.append(fact_claim(f))
        status = "direct"
    else:
        claims.append(conn("unknown"))
        if r.conflicts:
            claims.append(conn("conflict"))
            for group in r.conflicts:
                for f in group:
                    claims.append(fact_claim(f))
        elif r.missing_attributes:
            distinct = list(dict.fromkeys(r.missing_attributes))
            special = [x for x in distinct if x in ("superlative", "person", "reason")]
            # name the missing slot only when it is unambiguous; otherwise use the generic refusal
            m = special[-1] if special else (distinct[0] if len(distinct) == 1 else None)
            if m is None or (m not in LABELS and m != "superlative"):
                claims.append(conn("unknown_generic"))
            elif m == "superlative":
                claims.append(conn("superlative", word=r.superlative or ""))
            else:
                zh_l, en_l = LABELS.get(m, ("这一信息", "this information"))
                claims.append(conn("unknown_attr", name=name, label=zh_l if lang == "zh" else en_l))
            if r.related:
                claims.append(conn("related"))
                for f in r.related:
                    claims.append(fact_claim(f))
        else:
            claims.append(conn("unknown_no_attr"))
        status = "unknown"
    if r.context_reset and r.building_source == "mention":
        claims.append(conn("switched", name=name))
    return Composed(status, lang, claims, citations, suggestions=sugg, reason=r.reason)


def suggestions(kb: KB, bid: str, lang: str, exclude: List[str], limit: int = 3) -> List[str]:
    out = []
    for f in kb.facts_by_building.get(bid, []):
        if f.id in exclude:
            continue
        for q in kb.questions.get(f.id, {}).get(lang, [])[:1]:
            out.append(q)
        if len(out) >= limit:
            break
    return out


def validate(kb: KB, c: Composed) -> None:
    """Every fact sentence must be the reviewed statement of an active fact, cite >= 1 evidence item that has a
    non-empty verbatim excerpt (and did not fail online verification), and contain no number absent from its
    evidence/source date. Connector sentences must be fixed templates."""
    connector_texts = {v[c.language] for v in T.values()}
    by_marker = {ci["id"]: ci for ci in c.citations}
    for cl in c.claims:
        if cl.kind == "note":
            # written by the model and citing nothing: it may refuse, correct, confirm or ask, never state history
            from .saig_qa import check_note
            why = check_note(kb, cl.text, c.question, c.language)
            if why or cl.markers:
                raise ValidationError(f"sentence without a source is not allowed: {why or 'carries citation markers'}")
            continue
        if cl.kind == "generated":
            from .saig_qa import check_sentence
            facts = [kb.facts[x] for x in cl.fact_ids if x in kb.facts]
            if len(facts) != len(cl.fact_ids) or not cl.markers:
                raise ValidationError("generated sentence cites an unknown fact or no evidence")
            for m in cl.markers:
                ci = by_marker.get(m)
                if not ci or not any(ci["evidence_id"] in f.evidence_ids for f in facts):
                    raise ValidationError(f"citation [{m}] does not belong to the cited facts")
                if kb.evidence[ci["evidence_id"]]["verify_ok"] == 0:
                    raise ValidationError(f"evidence {ci['evidence_id']} failed online verification")
            why = check_sentence(kb, cl.text, facts, c.language)
            if why:
                raise ValidationError(f"generated sentence not supported: {why}")
            continue
        if cl.kind == "fact":
            f = kb.facts.get(cl.fact_id or "")
            if not f:
                raise ValidationError(f"unknown fact {cl.fact_id}")
            expected = f.statement_zh if c.language == "zh" else f.statement_en
            if cl.text != expected:
                raise ValidationError(f"sentence for {f.id} is not its reviewed statement")
            if not cl.markers:
                raise ValidationError(f"fact {f.id} has no citation")
            allowed = numbers_in(f.value)
            for m in cl.markers:
                ci = by_marker.get(m)
                if not ci or ci["fact_id"] != f.id and ci["evidence_id"] not in f.evidence_ids:
                    raise ValidationError(f"citation [{m}] does not belong to {f.id}")
                ev = kb.evidence[ci["evidence_id"]]
                if not ev["excerpt"].strip():
                    raise ValidationError(f"evidence {ev['id']} has empty excerpt")
                if ev["verify_ok"] == 0:
                    raise ValidationError(f"evidence {ev['id']} failed online verification")
                allowed |= numbers_in(ev["excerpt"]) | numbers_in(kb.sources[ev["source_id"]]["published_at"] or "")
            zh_nums = numbers_in(f.statement_zh)
            extra = numbers_in(cl.text) - allowed - (zh_nums if c.language == "en" and zh_nums <= allowed else set())
            if extra:
                raise ValidationError(f"numbers {sorted(extra)} in {f.id} are not in its evidence")
        else:
            if not any(_template_match(t, cl.text) for t in connector_texts):
                raise ValidationError("connector sentence is not a fixed template")


def _template_match(template: str, text: str) -> bool:
    if "{" not in template:
        return template == text
    import re
    pattern = "^" + re.escape(template)
    pattern = re.sub(r"\\\{[a-z_]+\\\}", ".+?", pattern) + "$"
    return re.match(pattern, text, flags=re.S) is not None
