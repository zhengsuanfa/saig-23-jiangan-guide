#!/usr/bin/env python3
"""Step 2 of the blind evaluation, run separately after freezing: compare frozen answers with tests/blind/blind-key.csv.
Objective checks only; anything needing judgement is marked needs_review, never auto-passed.
Usage: python3 scripts/score_blind.py [--frozen evidence/blind/blind-frozen.json]"""
import argparse
import csv
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFUSAL = ("暂无确切资料", "No reliable information is currently available")


def n(s):
    return unicodedata.normalize("NFKC", s or "").lower().replace(" ", "")


def score(item, key):
    r = item["response"] or {}
    checks = []
    add = lambda name, ok, detail: checks.append({"check": name, "ok": ok, "detail": detail})
    if item["httpStatus"] != 200:
        return "blocked", [{"check": "executed", "ok": False, "detail": f"HTTP {item['httpStatus']}"}]
    exp = key["expected_status"]
    st = r.get("status")
    add("status", st == exp, f"expected {exp}, got {st}")
    ans = r.get("answer", "")
    for frag in [x for x in key["must_include"].split("|") if x]:
        add("must_include", n(frag) in n(ans), f"answer contains “{frag}”")
    review = False
    for frag in [x for x in key["must_not_include"].split("|") if x]:
        if n(frag) in n(ans):
            if key["category"] == "wrong_premise":
                review = True
                checks.append({"check": "must_not_include", "ok": None, "detail": f"mentions false value “{frag}” — check it is only rejected (human review)"})
            else:
                add("must_not_include", False, f"answer must not contain “{frag}”")
    if exp == "unknown":
        add("refusal_text", any(m in ans for m in REFUSAL), "says 暂无确切资料 / No reliable information…")
    cits = r.get("citations") or []
    if st == "direct":
        # fact sentences: reviewed statements ("fact") and SAIG wording checked against the same evidence ("generated")
        facts = [c for c in r.get("claims", []) if c.get("kind") in ("fact", "generated")]
        add("every_fact_cited", bool(facts) and all(c.get("citationIds") for c in facts), "every fact sentence carries a citation")
        add("citations_verified", bool(cits) and all(c.get("verify_ok") == 1 and c.get("excerpt") and c.get("url") for c in cits),
            "citations have verified excerpt + URL")
        if key["source_url"]:
            add("cites_key_source", key["source_url"] in {c.get("url") for c in cits}, "cites the source named in the key")
    elif cits:
        add("citations_verified", all(c.get("verify_ok") == 1 for c in cits), "any related-fact citation is verified (no fabricated source)")
    lang = item["language"]
    add("language", r.get("language") == lang, f"answers in {lang}")
    if any(c["ok"] is False for c in checks):
        return "fail", checks
    return ("needs_review" if review else "pass"), checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", default=str(ROOT / "evidence/blind/blind-frozen.json"))
    ap.add_argument("--key", default=str(ROOT / "tests/blind/blind-key.csv"))
    ap.add_argument("--name", default="blind-report", help="output file name prefix in the frozen file's folder")
    a = ap.parse_args()
    frozen = json.loads(Path(a.frozen).read_text(encoding="utf-8"))
    with open(a.key, encoding="utf-8-sig", newline="") as f:
        keys = {r["id"]: r for r in csv.DictReader(f)}
    rows, by_cat = [], defaultdict(Counter)
    wrong_refusal = false_answer = 0
    paths = Counter()
    llm_calls = 0
    models: set = set()
    only_source = 0       # every check passed except "cites the source named in the key" (reported apart, not counted as pass)
    for it in frozen["items"]:
        k = keys[it["id"]]
        verdict, checks = score(it, k)
        r = it["response"] or {}
        paths[(r.get("generation") or {}).get("path", "rule" if r else "error")] += 1
        llm_calls += int((r.get("generation") or {}).get("llmCalls") or 0)
        if (r.get("generation") or {}).get("model") and (r.get("generation") or {}).get("llmCalls"):
            models.add(r["generation"]["model"])
        failed = [c for c in checks if c["ok"] is False]
        if verdict == "fail" and failed and all("source named in the key" in c["detail"] for c in failed):
            only_source += 1
        by_cat[k["category"]][verdict] += 1
        if k["expected_status"] == "direct" and r.get("status") == "unknown":
            wrong_refusal += 1
        if k["expected_status"] != "direct" and r.get("status") == "direct":
            false_answer += 1
        rows.append({"id": it["id"], "category": k["category"], "language": it["language"], "question": it["question"],
                     "expected_status": k["expected_status"], "status": r.get("status"), "answer": r.get("answer", ""),
                     "citations": " ".join(f"[{c['id']}]{c['evidence_id']}" for c in r.get("citations") or []),
                     "verdict": verdict, "basis": "；".join(f"{'✓' if c['ok'] else ('◻' if c['ok'] is None else '✗')}{c['detail']}" for c in checks),
                     "latency_ms": it["latencyMs"], "path": (r.get("generation") or {}).get("path", "")})
    out = Path(a.frozen).parent
    tot = Counter(r["verdict"] for r in rows)
    direct_rows = [r for r in rows if r["status"] == "direct"]
    with open(out / f"{a.name}.csv", "w", encoding="utf-8-sig", newline="") as f:
        f.write("# 独立盲测：客观项自动判定，需判断的标 needs_review；不是老师打分\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    md = [f"# 独立盲测报告（{len(rows)} 题）", "",
          "题目由未接触实现的子代理依据公开来源编写（见 tests/blind/README.md）。先由 `scripts/run_blind.py` 只发送问题并冻结真实回答，",
          "再由 `scripts/score_blind.py` 独立读取答案表评分。自动判定只看客观项；需要判断的标“待人工”。**这不是老师打分，也不预示现场成绩。**", "",
          f"- 冻结时间：{frozen['frozenAt']} · 环境：{frozen['env']} · 知识库：{frozen['knowledge'].get('version')} · 模式：{frozen['mode']} · 请求路径：{frozen.get('engine', 'auto')}",
          f"- 实际回答路径：" + " · ".join(f"{k} {v}" for k, v in sorted(paths.items())) + f" · 本次大模型调用 {llm_calls} 次" + (f"（{'、'.join(sorted(models))}）" if models else ""),
          f"- 结果：通过 {tot['pass']} · 失败 {tot['fail']} · 待人工 {tot['needs_review']} · 阻塞 {tot['blocked']}",
          f"- 错误拒答（应答却拒答）：{wrong_refusal} · 越界作答（应拒答/澄清却直接作答）：{false_answer}",
          f"- 其中“只因未引用答案表指定的那一篇来源”而失败：{only_source} 题（仍计为失败，单列供人工复核）",
          f"- 直接回答 {len(direct_rows)} 题，其中每句事实带已核验引用：{sum(1 for r in direct_rows if '✗every_fact_cited' not in r['basis'] and '✗citations' not in r['basis'])}",
          "", "| 类别 | 通过 | 失败 | 待人工 |", "|---|---|---|---|"]
    for cat, c in sorted(by_cat.items()):
        md.append(f"| {cat} | {c['pass']} | {c['fail']} | {c['needs_review']} |")
    md += ["", "| 题号 | 类别 | 问题 | 期望 | 实际 | 判定 | 依据 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['id']} | {r['category']} | {r['question']} | {r['expected_status']} | {r['status']} | {r['verdict']} | {r['basis'].replace('|', '/')} |")
    (out / f"{a.name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:12]))


if __name__ == "__main__":
    main()
