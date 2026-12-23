"""Narration scripts written by the language model from a building's reviewed facts.

The model gets every reviewed fact of the building (fact id + reviewed statement, which names its source) and writes a
short spoken guide in story order, each sentence citing the fact ids it rests on. The same release checks as answers
apply (saig_qa._check): a sentence must be supported by its cited facts and carry what each says; a sentence citing
nothing is dropped; sources that disagree cannot be cited one alone. One repair round, then failing sentences are
dropped. Fewer than MIN_SENTENCES left -> None, and the caller uses the prewritten script (reviewed statements in a
fixed order), saying so. Scripts are cached per building, language, knowledge-base version and model.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from . import llm
from .kb import KB
from .saig_qa import _check, _facts_block

MIN_SENTENCES = 3

NARR_SYSTEM = """你是“江岸听街”老建筑导览的讲解员，正在为站在{name}门前的游客写一段语音讲解词。你只能依据下面列出的“事实”。每条事实都摘自公开的地方志、文物保护公告、政府或媒体资料，已经人工核验；事实以外的任何内容，你都当作不知道。
要求：
- 写 5–9 句，按讲故事的顺序：何时、由谁、为什么而建，建筑是什么样子，后来和现在的用途，文物保护身份。挑最值得讲的事实，不必全部用上。
- 每句都在 fact_ids 里列出它依据的事实 id；只能复述所引事实已有的内容：不得增加任何新的年份、数字、人名、机构、地名、评价或推测，不用“据说、可能、也许、大概”这类说法；引号里的原文必须一字不差；尽量沿用事实的原话。
- 每句写出楼名，并保留出处说法（如“据……记载”“……报道称”）。
- 每句话都必须能单独读懂：不要用“该文、该报道、此楼、该楼、其、它、还称、同时称”这类指代上一句的说法。
- 标有“记载不一致”的事实，要引用就把不一致的几条都引上，分别说明各自出处，不能只挑其中一条。
- 不寒暄、不提问；全部用{lang_name}，适合朗读。
只输出 JSON 对象：{{"sentences": [{{"text": "...", "fact_ids": ["..."]}}]}}"""


def _validate_shape(allowed: List[str]):
    def v(obj: Any) -> dict:
        if not isinstance(obj, dict) or not isinstance(obj.get("sentences"), list) or not obj["sentences"]:
            raise ValueError("need a non-empty sentences list")
        out = []
        for s in obj["sentences"][:12]:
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
        return {"status": "direct", "sentences": out}
    return v


def generate(kb: KB, bid: str, lang: str, deadline: float, request_id: Optional[str] = None) -> Tuple[Optional[List[dict]], dict, List[llm.ChatResult]]:
    """(sentences [{text, fact_ids}] or None, info, calls). Raises llm.LLMError when the gateway fails."""
    b = kb.buildings[bid]
    facts = kb.facts_by_building.get(bid, [])
    system = NARR_SYSTEM.format(name=b["name_zh"], lang_name="中文" if lang == "zh" else "英文（English）")
    msgs = [{"role": "user", "content": f"请为{b['name_zh']}写讲解词。\n事实（只能用这些）：\n" + _facts_block(kb, facts, lang)}]
    validate = _validate_shape([f.id for f in facts])
    rid = request_id or f"narr_{bid}_{lang}_{int(time.time())}"
    raw, calls = llm.chat_json(msgs, system=system, validate=validate, purpose="narration", request_id=rid, max_tokens=1400,
                               deadline=deadline)
    checked = _check(kb, raw, "", lang, facts)
    info: Dict[str, Any] = {"repaired": False}
    if checked.problems and deadline - time.monotonic() > 8:
        feedback = ("下面这些句子没有通过出处核对：\n" + "\n".join(checked.problems) +
                    "\n请沿用所引事实的原话，写出楼名和出处，每句都列出 fact_ids；改不好的句子直接删掉。请输出修改后的完整 JSON。")
        try:
            raw2, calls2 = llm.chat_json(msgs + [{"role": "assistant", "content": calls[-1].text[:4000]}, {"role": "user", "content": feedback}],
                                         system=system, validate=validate, purpose="narration:recheck", request_id=rid, max_tokens=1400,
                                         deadline=deadline)
            calls += calls2
            info.update(repaired=True, firstProblems=checked.problems[:6])
            checked = _check(kb, raw2, "", lang, facts)
        except llm.LLMError as e:
            info["repairFailed"] = e.category
    info["dropped"] = [{"text": s["text"][:200], "reason": s["problem"]} for s in checked.sentences if s["problem"]]
    good = [{"text": s["text"], "fact_ids": s["fact_ids"]} for s in checked.sentences if not s["problem"] and s["fact_ids"]]
    info["kept"] = len(good)
    return (good if len(good) >= MIN_SENTENCES else None), info, calls
