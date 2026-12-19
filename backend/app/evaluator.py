"""Judge-side evaluator. It reads the answer key ONLY here, and only for runs whose raw results are already
frozen. Nothing in this module is imported by retrieval/compose/qa, and the key is never sent to the QA API.

Automatic checks are objective (status, key fragment present, cited URL, citation completeness, language).
Semantic acceptance stays with a human reviewer: an automatic "pass" is labelled as such and the report keeps
a separate human-review column."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional

from .config import ROOT

FIXTURES = ROOT / "docs" / "fixtures"
REFUSAL_MARKERS = ("暂无确切资料", "No reliable information is currently available")
CONNECTIVES = ("亦列", "也列", "或作")
# clauses in the key that tell the grader what to watch for (not content the answer must repeat)
INSTRUCTION_PREFIXES = ("不要", "不得", "必须", "按", "不杜撰", "不捏造", "cite", "must", "do not")


def load_cases() -> List[dict]:
    return json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))


def load_questions() -> List[dict]:
    with (FIXTURES / "questions.csv").open(encoding="utf-8-sig", newline="") as f:
        return [dict(r) for r in csv.DictReader(f)]


def load_answer_key() -> Dict[str, dict]:
    with (FIXTURES / "answer-key.csv").open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: dict(r) for r in csv.DictReader(f)}


def _n(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = s.replace("-", " ").replace("‐", " ")
    return re.sub(r"\s+", "", s)


def _is_instruction(part: str) -> bool:
    return part.strip().lower().startswith(INSTRUCTION_PREFIXES)


def key_fragments(expected: str) -> List[str]:
    """Content fragments of the expected answer's first sentence (grader instructions excluded; no semantics inferred)."""
    first = re.split(r"[。]|\.\s", expected.strip(), maxsplit=1)[0]
    parts = [p.strip() for p in re.split(r"[，,；;]", first) if p.strip()]
    out = []
    for p in parts:
        if _is_instruction(p):
            continue
        for c in CONNECTIVES:
            if p.startswith(c):
                p = p[len(c):]
        out.append(p)
    return out


def key_instructions(expected: str) -> List[str]:
    """Grader instructions in the key (e.g. “不要把始建和建成混为一谈”). They are shown for human review and never
    auto-marked as passed."""
    parts = [p.strip().rstrip(".。") for p in re.split(r"[。，,；;]|\.\s", expected.strip()) if p.strip()]
    return [p for p in parts if _is_instruction(p)]


def score_item(case_id: str, question_lang: str, response: Optional[dict], http_status: Optional[int], key: Optional[dict]) -> dict:
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    if key is None:
        return {"verdict": "needs_review", "checks": [{"check": "answer_key", "ok": False, "detail": "该题没有参考答案（评委新材料），需人工判定"}]}
    if response is None or http_status != 200:
        return {"verdict": "blocked", "checks": [{"check": "executed", "ok": False, "detail": f"未获得有效回答（HTTP {http_status}）"}]}
    expected = key["expected"]
    is_refusal = any(m in expected for m in REFUSAL_MARKERS)
    status = response.get("status")
    answer = response.get("answer", "")
    if is_refusal:
        add("status", status == "unknown", f"期望拒答 unknown，实际 {status}")
        add("refusal_text", any(m in answer for m in REFUSAL_MARKERS), "回答含“暂无确切资料 / No reliable information…”")
        add("no_fabricated_citation", not response.get("citations"), f"拒答不附出处（实际 {len(response.get('citations') or [])} 条）")
    else:
        add("status", status == "direct", f"期望直接回答 direct，实际 {status}")
        frags = key_fragments(expected)
        missing = [f for f in frags if _n(f) not in _n(answer)]
        add("key_fragments", not missing, ("包含参考要点：" + "、".join(frags)) if not missing else ("缺少：" + "、".join(missing)))
        urls = {c.get("url") for c in response.get("citations") or []}
        add("cited_source", key.get("url") in urls, f"引用含参考出处 {key.get('url')}")
        cits = response.get("citations") or []
        complete = bool(cits) and all(c.get("excerpt") and c.get("locator") and c.get("url") and c.get("evidence_id") for c in cits)
        add("citation_complete", complete, f"{len(cits)} 条引用均含证据 ID、定位与原文短摘")
        verified = bool(cits) and all(c.get("verify_ok") == 1 for c in cits)
        add("citation_verified_online", verified, "引用摘录均已在线逐字核验")
        claims = response.get("claims") or []
        # fact sentences: reviewed statements ("fact") and SAIG wording checked against the same evidence ("generated")
        fact_claims = [c for c in claims if c.get("kind") in ("fact", "generated")]
        add("every_fact_cited", bool(fact_claims) and all(c.get("citationIds") for c in fact_claims), "每条事实句都带引用编号")
    if question_lang.lower().startswith("english"):
        add("language", response.get("language") == "en", f"英文题需英文作答（实际 {response.get('language')}）")
    elif question_lang.startswith("中文"):
        add("language", response.get("language") == "zh", f"中文题中文作答（实际 {response.get('language')}）")
    for ins in key_instructions(expected):
        checks.append({"check": "human_review", "ok": None, "manual": True, "detail": f"需人工核对：{ins}"})
    auto = [c for c in checks if not c.get("manual")]
    verdict = "pass" if all(c["ok"] for c in auto) else "fail"
    return {"verdict": verdict, "checks": checks}
