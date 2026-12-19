"""Judge workspace: isolated demo sessions, evaluation runs (execute -> freeze -> score), human review,
imported materials and reports. Reset only ever deletes rows of the caller's own demo session."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import secrets
import sqlite3
from typing import List, Optional

from . import evaluator
from .config import get_settings
from .db import new_id, now_iso, tx
from .errors import ApiError
from .jobs import enqueue
from .qa import token_hash

DEMO_TTL_HOURS = 12


def create_demo(conn: sqlite3.Connection, label: Optional[str]) -> dict:
    token = secrets.token_urlsafe(24)
    did = new_id("demo")
    conn.execute("INSERT INTO demo_session(id, token_sha256, label, created_at, expires_at) VALUES (?,?,?,?,?)",
                 (did, token_hash(token), (label or "现场演示")[:60], now_iso(), now_iso(DEMO_TTL_HOURS * 3600)))
    return {"id": did, "token": token, "label": label or "现场演示", "expiresInHours": DEMO_TTL_HOURS}


def demo_from_token(conn: sqlite3.Connection, token: Optional[str], required: bool = True) -> Optional[sqlite3.Row]:
    if not token:
        if required:
            raise ApiError(401, "UNAUTHORIZED", "需要演示令牌 X-Demo-Token（在评委页“开始演示”获取）/ demo token required")
        return None
    row = conn.execute("SELECT * FROM demo_session WHERE token_sha256=?", (token_hash(token),)).fetchone()
    if not row:
        raise ApiError(401, "UNAUTHORIZED", "演示令牌无效 / invalid demo token")
    if row["expires_at"] < now_iso():
        raise ApiError(401, "UNAUTHORIZED", "演示会话已过期，请重新开始 / demo session expired")
    return row


def check_owner(demo: sqlite3.Row, demo_id: str) -> None:
    if demo["id"] != demo_id:
        raise ApiError(403, "FORBIDDEN", "只能操作本次演示的数据 / resource belongs to another demo session")


def demo_state(conn: sqlite3.Connection, demo: sqlite3.Row) -> dict:
    did = demo["id"]
    q = lambda sql: conn.execute(sql, (did,)).fetchone()[0]  # noqa: E731
    return {"id": did, "label": demo["label"], "createdAt": demo["created_at"], "expiresAt": demo["expires_at"],
            "conversations": q("SELECT count(*) FROM conversation WHERE demo_id=?"),
            "turns": q("SELECT count(*) FROM turn WHERE conversation_id IN (SELECT id FROM conversation WHERE demo_id=?)"),
            "transcripts": q("SELECT count(*) FROM transcript WHERE demo_id=?"),
            "runs": q("SELECT count(*) FROM eval_run WHERE demo_id=?"),
            "materials": q("SELECT count(*) FROM judge_material WHERE demo_id=?")}


def reset_demo(conn: sqlite3.Connection, demo: sqlite3.Row) -> dict:
    did = demo["id"]
    before = demo_state(conn, demo)
    with tx(conn):
        conn.execute("DELETE FROM job WHERE demo_id=?", (did,))
        conn.execute("DELETE FROM eval_run WHERE demo_id=?", (did,))          # cascades items / verdicts
        conn.execute("DELETE FROM judge_material WHERE demo_id=?", (did,))
        conn.execute("DELETE FROM transcript WHERE demo_id=?", (did,))
        conn.execute("DELETE FROM conversation WHERE demo_id=?", (did,))      # cascades turns / citations
    after = demo_state(conn, demo)
    return {"deleted": {k: before[k] - after[k] for k in ("conversations", "turns", "transcripts", "runs", "materials")}, "state": after}


def suite_cases(conn: sqlite3.Connection, demo_id: str, suite: str, case_ids: Optional[List[str]], custom: Optional[List[dict]]) -> List[dict]:
    if suite == "benchmark":
        # blind: only id / language / question from questions.csv go to the run; expected answers stay out
        rows = [{"case_id": f"23-{int(r['id']):02d}", "language": r["language"], "question": r["question"]} for r in evaluator.load_questions()]
        if case_ids:
            rows = [r for r in rows if r["case_id"] in set(case_ids)]
        if not rows:
            raise ApiError(422, "VALIDATION_ERROR", "没有匹配的用例 / no matching cases", {"field": "case_ids"})
        return rows
    if suite.startswith("material:"):
        mid = suite.split(":", 1)[1]
        row = conn.execute("SELECT * FROM judge_material WHERE id=?", (mid,)).fetchone()
        if not row:
            raise ApiError(404, "NOT_FOUND", "材料不存在 / material not found")
        if row["demo_id"] != demo_id:
            raise ApiError(403, "FORBIDDEN", "只能使用本次演示导入的材料 / material belongs to another demo")
        rows = json.loads(row["cases_json"])
        if case_ids:
            rows = [r for r in rows if r["case_id"] in set(case_ids)]
        return rows
    if suite == "adhoc":
        if not custom:
            raise ApiError(422, "VALIDATION_ERROR", "adhoc 需要 questions / adhoc requires questions", {"field": "questions"})
        return [{"case_id": c.get("case_id") or f"adhoc-{i + 1}", "language": c.get("language") or "auto", "question": c["question"],
                 "input_mode": c.get("input_mode", "text"), "transcript_id": c.get("transcript_id")} for i, c in enumerate(custom)]
    raise ApiError(422, "VALIDATION_ERROR", "未知 suite / unknown suite", {"field": "suite"})


def create_run(conn: sqlite3.Connection, demo: sqlite3.Row, suite: str, case_ids: Optional[List[str]], custom: Optional[List[dict]],
               idem: Optional[str], engine: str = "auto") -> dict:
    if idem:
        row = conn.execute("SELECT id, job_id FROM eval_run WHERE id IN (SELECT json_extract(payload_json,'$.run_id') FROM job WHERE idempotency_key=?)",
                           (f"{demo['id']}:{idem}",)).fetchone()
        if row:
            return {"runId": row[0], "jobId": row[1], "idempotentReplay": True}
    active = conn.execute("SELECT count(*) FROM job WHERE demo_id=? AND type='eval.run' AND status IN ('queued','running')", (demo["id"],)).fetchone()[0]
    if active >= 2:
        raise ApiError(429, "RATE_LIMITED", "本演示已有批量任务在运行，请等待完成 / a batch run is already in progress", headers={"Retry-After": "10"})
    cases = suite_cases(conn, demo["id"], suite, case_ids, custom)
    if len(cases) > 200:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "单次最多 200 题 / at most 200 cases per run")
    s = get_settings()
    run_id = new_id("run")
    env = {"env": s.env, "version": s.version, "git": s.git_sha, "asr": s.asr_model_name, "tts": s.tts_engine,
           "mode": "real-local (本机真实服务，非沙箱)", "engine": engine}
    if engine in ("auto", "saig"):
        from . import llm
        env["saig"] = {"state": llm.status()["state"], "model": llm.load_config().model or None}
    with tx(conn):
        conn.execute("INSERT INTO eval_run(id, demo_id, suite, case_ids_json, status, created_at, env_json) VALUES (?,?,?,?, 'queued', ?, ?)",
                     (run_id, demo["id"], suite, json.dumps([c["case_id"] for c in cases]), now_iso(), json.dumps(env, ensure_ascii=False)))
        for i, c in enumerate(cases):
            conn.execute("INSERT INTO eval_item(run_id, case_id, seq, language, question, request_json) VALUES (?,?,?,?,?,?)",
                         (run_id, c["case_id"], i, c["language"], c["question"],
                          json.dumps({"question": c["question"], "lang": "auto", "input_mode": c.get("input_mode", "text"),
                                      "transcript_id": c.get("transcript_id"), "engine": engine}, ensure_ascii=False)))
        job_id = enqueue(conn, "eval.run", {"run_id": run_id}, demo_id=demo["id"], idempotency_key=(f"{demo['id']}:{idem}" if idem else None), total=len(cases))
        conn.execute("UPDATE eval_run SET job_id=? WHERE id=?", (job_id, run_id))
    return {"runId": run_id, "jobId": job_id, "cases": len(cases)}


def run_view(conn: sqlite3.Connection, run_id: str, demo: sqlite3.Row, include_expected: bool = False) -> dict:
    run = conn.execute("SELECT * FROM eval_run WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise ApiError(404, "NOT_FOUND", "评测不存在 / run not found")
    check_owner(demo, run["demo_id"])
    job = conn.execute("SELECT status, progress, total, error FROM job WHERE id=?", (run["job_id"],)).fetchone()
    verdicts = {}
    for v in conn.execute("SELECT * FROM eval_verdict WHERE run_id=?", (run_id,)):
        verdicts.setdefault(v["case_id"], {})[v["evaluator"]] = {"verdict": v["verdict"], "checks": json.loads(v["checks_json"]), "note": v["note"],
                                                                  "createdAt": v["created_at"]}
    key = evaluator.load_answer_key() if (include_expected and run["frozen_at"]) else {}
    items = []
    for it in conn.execute("SELECT * FROM eval_item WHERE run_id=? ORDER BY seq", (run_id,)):
        resp = json.loads(it["response_json"]) if it["response_json"] else None
        item = {"caseId": it["case_id"], "language": it["language"], "question": it["question"], "httpStatus": it["http_status"],
                "latencyMs": it["latency_ms"], "error": it["error"], "startedAt": it["started_at"], "executedAt": it["executed_at"],
                "response": _redact(resp), "verdicts": verdicts.get(it["case_id"], {})}
        if key and run["suite"] == "benchmark":
            k = key.get(str(int(it["case_id"].split("-")[1])))
            item["expected"] = k
        items.append(item)
    return {"id": run["id"], "suite": run["suite"], "status": run["status"], "createdAt": run["created_at"], "frozenAt": run["frozen_at"],
            "env": json.loads(run["env_json"]), "job": dict(job) if job else None, "items": items, "summary": summarize(items)}


def _redact(resp: Optional[dict]) -> Optional[dict]:
    if not resp:
        return resp
    r = dict(resp)
    r.pop("conversationToken", None)   # never echo credentials into judge views / reports
    return r


def summarize(items: List[dict]) -> dict:
    s = {"total": len(items), "executed": 0, "pass": 0, "fail": 0, "blocked": 0, "needs_review": 0, "untested": 0,
         "human_reviewed": 0, "unknown_answers": 0, "direct_answers": 0, "wrong_refusals": 0, "avg_latency_ms": None}
    lat = []
    for it in items:
        if it["executedAt"]:
            s["executed"] += 1
        if it["latencyMs"] is not None:
            lat.append(it["latencyMs"])
        resp = it.get("response") or {}
        if resp.get("status") == "unknown":
            s["unknown_answers"] += 1
        if resp.get("status") == "direct":
            s["direct_answers"] += 1
        v = it["verdicts"].get("human") or it["verdicts"].get("auto")
        if "human" in it["verdicts"]:
            s["human_reviewed"] += 1
        if not v:
            s["untested"] += 1
        else:
            s[v["verdict"]] = s.get(v["verdict"], 0) + 1
            auto = it["verdicts"].get("auto")
            if auto and any(c["check"] == "status" and not c["ok"] and "期望直接回答" in c["detail"] for c in auto["checks"]) and resp.get("status") == "unknown":
                s["wrong_refusals"] += 1
    s["avg_latency_ms"] = int(sum(lat) / len(lat)) if lat else None
    return s


def score_run(conn: sqlite3.Connection, run_id: str, demo: sqlite3.Row) -> dict:
    run = conn.execute("SELECT * FROM eval_run WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise ApiError(404, "NOT_FOUND", "评测不存在 / run not found")
    check_owner(demo, run["demo_id"])
    if not run["frozen_at"]:
        raise ApiError(409, "CONFLICT", "回答尚未冻结，先等执行完成再评分 / run not frozen yet")
    key = evaluator.load_answer_key() if run["suite"] == "benchmark" else {}
    with tx(conn):
        for it in conn.execute("SELECT * FROM eval_item WHERE run_id=?", (run_id,)).fetchall():
            k = key.get(str(int(it["case_id"].split("-")[1]))) if run["suite"] == "benchmark" else None
            resp = json.loads(it["response_json"]) if it["response_json"] else None
            res = evaluator.score_item(it["case_id"], it["language"], resp, it["http_status"], k)
            conn.execute("INSERT OR REPLACE INTO eval_verdict(run_id, case_id, evaluator, verdict, checks_json, note, created_at) VALUES (?,?, 'auto', ?,?,?,?)",
                         (run_id, it["case_id"], res["verdict"], json.dumps(res["checks"], ensure_ascii=False), None, now_iso()))
        conn.execute("UPDATE eval_run SET status='scored' WHERE id=?", (run_id,))
    return run_view(conn, run_id, demo, include_expected=True)


def review(conn: sqlite3.Connection, run_id: str, demo: sqlite3.Row, case_id: str, verdict: str, note: str) -> dict:
    run = conn.execute("SELECT * FROM eval_run WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise ApiError(404, "NOT_FOUND", "评测不存在 / run not found")
    check_owner(demo, run["demo_id"])
    if not conn.execute("SELECT 1 FROM eval_item WHERE run_id=? AND case_id=?", (run_id, case_id)).fetchone():
        raise ApiError(404, "NOT_FOUND", "用例不存在 / case not in run")
    conn.execute("INSERT OR REPLACE INTO eval_verdict(run_id, case_id, evaluator, verdict, checks_json, note, created_at) VALUES (?,?, 'human', ?, '[]', ?, ?)",
                 (run_id, case_id, verdict, note[:500], now_iso()))
    return run_view(conn, run_id, demo, include_expected=True)


def import_material(conn: sqlite3.Connection, demo: sqlite3.Row, filename: str, data: bytes) -> dict:
    if len(data) > 256 * 1024:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "材料不超过 256 KB / material must be <= 256 KB")
    if data[:4] in (b"PK\x03\x04", b"%PDF") or b"\x00" in data[:2048]:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "请上传 UTF-8 CSV（列：id,language,question）/ upload a UTF-8 CSV")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "CSV 需为 UTF-8 编码 / CSV must be UTF-8")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "question" not in [f.strip() for f in reader.fieldnames]:
        raise ApiError(422, "VALIDATION_ERROR", "CSV 需包含 question 列（可选 id, language）/ CSV needs a question column", {"field": "file"})
    cases = []
    for i, r in enumerate(reader, 1):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        q = r.get("question", "")
        if not q:
            continue
        if len(q) > 500:
            raise ApiError(422, "VALIDATION_ERROR", f"第 {i} 行问题超过 500 字 / row {i} question too long")
        cases.append({"case_id": f"new-{(r.get('id') or str(i))[:20]}", "language": r.get("language") or "auto", "question": q})
    if not cases:
        raise ApiError(422, "VALIDATION_ERROR", "CSV 没有可用问题 / no questions in CSV")
    if len(cases) > 200:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", "最多 200 题 / at most 200 questions")
    mid = new_id("mat")
    conn.execute("INSERT INTO judge_material(id, demo_id, filename, sha256, bytes, cases_json, created_at) VALUES (?,?,?,?,?,?,?)",
                 (mid, demo["id"], filename[:120], hashlib.sha256(data).hexdigest(), len(data), json.dumps(cases, ensure_ascii=False), now_iso()))
    return {"id": mid, "filename": filename, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "cases": cases}


REPORT_HEADER_NOTE = "示例分不是老师打分：自动判定只核对客观项（状态、要点、出处、引用完整与语言），语义是否正确以人工复核为准。"


def report_rows(view: dict) -> List[dict]:
    rows = []
    for it in view["items"]:
        resp = it.get("response") or {}
        auto = it["verdicts"].get("auto") or {}
        human = it["verdicts"].get("human") or {}
        exp = it.get("expected") or {}
        rows.append({
            "case_id": it["caseId"], "language": it["language"], "question": it["question"], "status": resp.get("status"),
            "answer": resp.get("answer"), "citation_urls": " ".join(sorted({c.get("url", "") for c in resp.get("citations") or []})),
            "evidence_ids": " ".join(c.get("evidence_id", "") for c in resp.get("citations") or []),
            "expected": exp.get("expected", ""), "expected_url": exp.get("url", ""), "latency_ms": it["latencyMs"], "http_status": it["httpStatus"],
            "auto_verdict": auto.get("verdict", "untested"),
            "auto_basis": "；".join(f"{'◻' if c.get('manual') else ('✓' if c['ok'] else '✗')}{c['check']}:{c['detail']}" for c in auto.get("checks", [])),
            "human_verdict": human.get("verdict", "待复核"), "human_note": human.get("note") or "",
            "mode": "real-local", "executed_at": it["executedAt"],
        })
    return rows
