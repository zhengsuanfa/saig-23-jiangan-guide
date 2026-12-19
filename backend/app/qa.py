"""Question answering service: conversation context -> retrieval -> composition -> validation -> persistence."""
from __future__ import annotations

import hashlib
import os
import json
import secrets
import sqlite3
import time
from typing import Optional

from . import kb as kbmod
from . import llm
from .compose import Composed, ValidationError, compose, validate
from .db import new_id, now_iso, tx
from .errors import ApiError
from .retrieval import retrieve
from .textnorm import detect_lang


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_conversation(conn: sqlite3.Connection, conversation_id: str, token: Optional[str]) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM conversation WHERE id=?", (conversation_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "会话不存在 / conversation not found")
    if not token:
        raise ApiError(401, "UNAUTHORIZED", "缺少会话令牌 X-Conversation-Token / missing conversation token")
    if not secrets.compare_digest(row["owner_sha256"], token_hash(token)):
        raise ApiError(403, "FORBIDDEN", "无权访问该会话 / not the owner of this conversation")
    return row


def answer_payload(kb: kbmod.KB, c: Composed, building_id: Optional[str]) -> dict:
    claims = []
    for i, cl in enumerate(c.claims, 1):
        claims.append({"id": f"c{i}", "kind": cl.kind, "text": cl.text, "factId": cl.fact_id, "factIds": cl.fact_ids or ([cl.fact_id] if cl.fact_id else []),
                       "evidenceIds": sorted({ci["evidence_id"] for ci in c.citations if ci["id"] in cl.markers}),
                       "citationIds": cl.markers})
    src_ids = []
    for ci in c.citations:
        if ci["source_id"] not in src_ids:
            src_ids.append(ci["source_id"])
    sources = [{k: kb.sources[s][k] for k in ("id", "title", "org", "platform", "url", "published_at", "verified_at")} for s in src_ids]
    b = kb.buildings.get(building_id) if building_id else None
    return {
        "answer": c.answer, "language": c.language, "status": c.status, "claims": claims,
        "citationIds": [ci["id"] for ci in c.citations], "citations": c.citations, "sources": sources,
        "building": ({"id": b["id"], "name_zh": b["name_zh"], "search_alias_en": b["search_alias_en"]} if b else None),
        "clarifyOptions": c.clarify_options, "suggestions": c.suggestions,
    }


def ask(conn: sqlite3.Connection, *, question: str, lang: str = "auto", building_id: Optional[str] = None,
        conversation_id: Optional[str] = None, conversation_token: Optional[str] = None, input_mode: str = "text",
        transcript_id: Optional[str] = None, idempotency_key: Optional[str] = None, demo_id: Optional[str] = None,
        focus_building_id: Optional[str] = None, engine: str = "auto", request_id: Optional[str] = None) -> dict:
    t0 = time.perf_counter()
    kb = kbmod.load(conn)
    if building_id and building_id not in kb.buildings:
        raise ApiError(422, "VALIDATION_ERROR", "未知建筑 / unknown building_id", {"field": "building_id"})
    if focus_building_id and focus_building_id not in kb.buildings:
        raise ApiError(422, "VALIDATION_ERROR", "未知建筑 / unknown focus_building_id", {"field": "focus_building_id"})
    new_token = None
    if conversation_id:
        conv = get_conversation(conn, conversation_id, conversation_token)
        if idempotency_key:
            prev = conn.execute("SELECT response_json FROM turn WHERE conversation_id=? AND idempotency_key=?",
                                (conversation_id, idempotency_key)).fetchone()
            if prev:
                out = json.loads(prev[0])
                out["idempotentReplay"] = True
                return out
    else:
        new_token = secrets.token_urlsafe(24)
        conversation_id = new_id("conv")
        conn.execute("INSERT INTO conversation(id, owner_sha256, demo_id, building_id, lang, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                     (conversation_id, token_hash(new_token), demo_id, building_id, lang, now_iso(), now_iso()))
        conv = conn.execute("SELECT * FROM conversation WHERE id=?", (conversation_id,)).fetchone()

    q_lang = detect_lang(question)
    if lang in ("zh", "en") and q_lang != lang and len(question.strip()) <= 3:
        q_lang = lang
    context_building = conv["building_id"]
    last_attr = conv["last_attribute"]
    if building_id and context_building and building_id != context_building:
        last_attr = None   # the user moved to another building: clear context
    if focus_building_id:
        building_id = focus_building_id
        if context_building and context_building != focus_building_id:
            last_attr = None
    rid = request_id or new_id("req")
    use_saig = engine == "saig" or (engine == "auto" and llm.available())
    gen: dict = {"requested": engine, "path": "rule", "nlu": None, "compose": None, "model": None, "llmCalls": 0,
                 "llmLatencyMs": 0, "llmRequestIds": [], "upstreamIds": []}
    # a visitor is standing in the street: the SAIG path gets a bounded time budget, then the rule path answers
    budget = float(os.environ.get("SAIG_QA_BUDGET_S", "30"))
    t_start = time.monotonic()
    composed: Optional[Composed] = None
    if use_saig:
        from . import saig_qa
        gen["model"] = llm.load_config().model or None
        ma = saig_qa.answer_question(kb, question=question, lang=q_lang, request_building=building_id, context_building=context_building,
                                     focus_building=focus_building_id, history=[] if new_token else _recent_turns(conn, conversation_id),
                                     request_id=rid, conversation_id=conversation_id, t_start=t_start, budget=budget)
        _count(gen, ma.calls)
        gen["nlu"], gen["compose"] = ma.nlu, ma.compose
        if ma.composed is not None:
            try:
                validate(kb, ma.composed)   # the same release check as every answer
                composed = ma.composed
            except ValidationError as exc:
                gen["compose"] = {**(gen["compose"] or {}), "status": f"fallback:release_check:{exc}"[:200]}
        if composed is not None:
            gen["path"] = "saig"                 # the model read the question and wrote the answer; every sentence checked
            retrieval = ma.retrieval
            turn_building, context_reset = ma.retrieval["building_id"], ma.context_reset
            new_building = ma.building_id or context_building
            cited = ma.retrieval["fact_ids"]
            new_attr = kb.facts[cited[0]].attribute if cited else (None if context_reset else last_attr)
        else:
            gen["path"] = "rule_fallback"        # the model was unavailable or nothing it wrote could be released: rule path
    if composed is None:
        r = retrieve(kb, question, q_lang, building_id, context_building, last_attr, focus_building_id)
        composed = compose(kb, r)
        try:
            validate(kb, composed)
        except ValidationError as exc:
            # never release an unverifiable sentence: degrade to an explicit refusal
            r.facts, r.related, r.conflicts, r.missing_attributes = [], [], [], []
            r.reason = f"validation_failed: {exc}"
            composed = compose(kb, r)
            composed.status = "unknown"
        retrieval = r.as_dict()
        turn_building, context_reset = r.building_id, r.context_reset
        new_building = r.building_id or context_building
        new_attr = r.attributes[0][0] if r.attributes else (None if r.context_reset else last_attr)
    payload = answer_payload(kb, composed, turn_building)
    latency = int((time.perf_counter() - t0) * 1000)
    turn_id = new_id("turn")
    payload.update({"turnId": turn_id, "conversationId": conversation_id, "kbVersion": kb.version, "latencyMs": latency,
                    "generation": gen, "requestId": rid,
                    "retrieval": retrieval, "contextReset": context_reset, "inputMode": input_mode, "transcriptId": transcript_id})
    try:
        with tx(conn):
            seq = conn.execute("SELECT coalesce(max(seq),0)+1 FROM turn WHERE conversation_id=?", (conversation_id,)).fetchone()[0]
            conn.execute(
                "INSERT INTO turn(id, conversation_id, seq, question, question_lang, input_mode, transcript_id, building_id, status, answer, answer_lang,"
                " response_json, retrieval_json, latency_ms, idempotency_key, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (turn_id, conversation_id, seq, question, q_lang, input_mode, transcript_id, turn_building, composed.status, payload["answer"],
                 composed.language, json.dumps(payload, ensure_ascii=False), json.dumps(retrieval, ensure_ascii=False), latency, idempotency_key, now_iso()))
            for ci in composed.citations:
                conn.execute("INSERT INTO citation(turn_id, marker, fact_id, evidence_id, source_id) VALUES (?,?,?,?,?)",
                             (turn_id, ci["id"], ci["fact_id"], ci["evidence_id"], ci["source_id"]))
            conn.execute("UPDATE conversation SET building_id=?, last_attribute=?, updated_at=? WHERE id=?",
                         (new_building, new_attr, now_iso(), conversation_id))
    except sqlite3.IntegrityError:
        if idempotency_key:  # concurrent duplicate submit with the same key: return the stored one
            prev = conn.execute("SELECT response_json FROM turn WHERE conversation_id=? AND idempotency_key=?",
                                (conversation_id, idempotency_key)).fetchone()
            if prev:
                out = json.loads(prev[0])
                out["idempotentReplay"] = True
                return out
        raise
    payload["turnSeq"] = seq
    if new_token:
        payload["conversationToken"] = new_token
    return payload


def _recent_turns(conn: sqlite3.Connection, conversation_id: str, n: int = 2) -> list:
    """The last turns of this conversation, oldest first: what the model needs to read a follow-up question."""
    rows = conn.execute("SELECT question, answer, building_id FROM turn WHERE conversation_id=? ORDER BY seq DESC LIMIT ?",
                        (conversation_id, n)).fetchall()
    return [{"question": r["question"], "answer": r["answer"], "building_id": r["building_id"]} for r in reversed(rows)]


def _count(gen: dict, results) -> None:
    for res in results or []:
        gen["llmCalls"] += 1
        gen["llmLatencyMs"] += res.latency_ms
        if res.request_id not in gen["llmRequestIds"]:
            gen["llmRequestIds"].append(res.request_id)
        if res.upstream_id:
            gen["upstreamIds"].append(res.upstream_id)


def conversation_view(conn: sqlite3.Connection, conversation_id: str, token: Optional[str]) -> dict:
    conv = get_conversation(conn, conversation_id, token)
    turns = []
    for t in conn.execute("SELECT * FROM turn WHERE conversation_id=? ORDER BY seq", (conversation_id,)):
        resp = json.loads(t["response_json"])
        turns.append({"id": t["id"], "seq": t["seq"], "question": t["question"], "questionLang": t["question_lang"],
                      "inputMode": t["input_mode"], "transcriptId": t["transcript_id"], "createdAt": t["created_at"],
                      "status": t["status"], "answer": t["answer"], "language": t["answer_lang"], "claims": resp["claims"],
                      "citationIds": resp["citationIds"], "citations": resp["citations"], "sources": resp["sources"],
                      "building": resp.get("building"), "suggestions": resp.get("suggestions", []),
                      "clarifyOptions": resp.get("clarifyOptions", []), "contextReset": resp.get("contextReset", False),
                      "generation": resp.get("generation"), "requestId": resp.get("requestId"),
                      "latencyMs": t["latency_ms"]})
    return {"id": conv["id"], "buildingId": conv["building_id"], "createdAt": conv["created_at"], "updatedAt": conv["updated_at"],
            "demoId": conv["demo_id"], "turns": turns}
