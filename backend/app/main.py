"""江岸听街 API (FastAPI). All endpoints live under /api/v1; OpenAPI at /api/v1/openapi.json, docs at /api/v1/docs."""
from __future__ import annotations

import csv
import io
import json
import logging
import secrets
import shutil
import threading
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import evaluator, jobs, judge, llm
from . import kb as kbmod
from . import qa, speech, volc_tts
from .config import ROOT, get_settings
from .db import connect, migrate, now_iso, schema_version, tx
from .compose import LABELS
from .errors import ERROR_CODES, ApiError
from .main_services import (audio_view, building_detail, building_summary, narration, synthesize_narration, synthesize_texts)

log = logging.getLogger("api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s api %(levelname)s %(message)s")

TAGS = [{"name": "system"}, {"name": "buildings"}, {"name": "qa"}, {"name": "sources"}, {"name": "speech"}, {"name": "jobs"}, {"name": "judge"}, {"name": "admin"}]
app = FastAPI(title="江岸听街 Jiang'an Street Listening API", version=get_settings().version, openapi_url="/api/v1/openapi.json",
              docs_url="/api/v1/docs", redoc_url=None, openapi_tags=TAGS,
              description="江岸老街故事讲解智能体（SAIG #23）。检索与生成分离，每条事实句可追溯到证据 ID 与原文短摘；证据不足时返回 status=unknown（暂无确切资料）。")


# ------------------------------------------------------------------ models
class ErrorBody(BaseModel):
    code: str
    message: str
    requestId: str
    details: Optional[Any] = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class QuestionIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="游客的问题（中文或英文）")
    lang: str = Field("auto", pattern="^(auto|zh|en)$", description="界面语言偏好；回答语言跟随问题语言")
    building_id: Optional[str] = Field(None, max_length=40, description="当前所在建筑（来自界面）；问题里点名的建筑优先")
    conversation_id: Optional[str] = Field(None, max_length=60)
    input_mode: str = Field("text", pattern="^(text|voice)$")
    transcript_id: Optional[str] = Field(None, max_length=60)
    focus_building_id: Optional[str] = Field(None, max_length=40, description="澄清（clarify）后游客选中的建筑，覆盖问题中的歧义")
    engine: str = Field("auto", pattern="^(auto|rule|saig)$",
                        description="auto：SAIG 可用时走模型路径（模型判断楼栋、依据该楼全部已核验事实写出回答，服务器逐句核对证据），否则规则路径；rule：只用规则路径；saig：要求 SAIG，失败则回落规则路径并在 generation.path 标明")


class ClaimOut(BaseModel):
    id: str
    kind: str = Field(..., description="generated：模型写的句子，带事实与证据引用；note：模型写的拒答、更正、确认或反问句，不含史实、不带引用；fact：审定原句；connector：规则路径的固定连接句")
    text: str
    factId: Optional[str] = None
    factIds: List[str] = Field(default_factory=list, description="该句依据的事实 id（SAIG 措辞句可合并多条事实）")
    evidenceIds: List[str]
    citationIds: List[int]


class CitationOut(BaseModel):
    id: int
    fact_id: str
    evidence_id: str
    source_id: str
    title: str
    org: str
    platform: str
    url: str
    published_at: Optional[str] = None
    locator: str
    excerpt: str
    verified_at: Optional[str] = None
    verify_ok: Optional[int] = None


class SourceRef(BaseModel):
    id: str
    title: str
    org: str
    platform: str
    url: str
    published_at: Optional[str] = None
    verified_at: Optional[str] = None


class AnswerOut(BaseModel):
    answer: str
    language: str = Field(..., description="zh | en")
    status: str = Field(..., description="direct | clarify | unknown | unavailable")
    claims: List[ClaimOut]
    citationIds: List[int]
    citations: List[CitationOut]
    sources: List[SourceRef]
    building: Optional[Dict[str, Any]] = None
    clarifyOptions: List[Dict[str, Any]]
    suggestions: List[str]
    turnId: str
    turnSeq: Optional[int] = None
    conversationId: str
    conversationToken: Optional[str] = Field(None, description="仅在新建会话时返回一次；之后用 X-Conversation-Token 访问")
    kbVersion: str
    latencyMs: int
    retrieval: Dict[str, Any] = Field(..., description="检索结果（与生成分离）：命中建筑、问法、事实与证据候选")
    contextReset: bool
    inputMode: str
    transcriptId: Optional[str] = None
    idempotentReplay: Optional[bool] = None
    requestId: Optional[str] = None
    generation: Optional[Dict[str, Any]] = Field(None, description="回答路径：path=saig（模型判断楼栋并写出每句回答，逐句核对证据）| rule_fallback（模型不可用或没有可发布的句子，改用规则路径）| rule；"
                                                 "saig_nlu_template 只出现在改版前保存的回答里；"
                                                 "nlu/compose 各自状态、模型名、调用次数、耗时与请求 ID")


class SynthesizeIn(BaseModel):
    kind: str = Field(..., pattern="^(narration|answer|text)$")
    building_id: Optional[str] = Field(None, max_length=40)
    lang: str = Field("zh", pattern="^(zh|en)$")
    turn_id: Optional[str] = Field(None, max_length=60)
    text: Optional[str] = Field(None, max_length=600)


class RunIn(BaseModel):
    suite: str = Field("benchmark", description="benchmark（questions.csv 盲测）| material:<id> | adhoc")
    case_ids: Optional[List[str]] = None
    questions: Optional[List[Dict[str, Any]]] = Field(None, description="adhoc 时的题目 [{question, language?, case_id?, input_mode?, transcript_id?}]")
    engine: str = Field("auto", pattern="^(auto|rule|saig)$", description="回答路径：auto | rule（只用规则）| saig（要求 SAIG，失败回落并标明）")


class ReviewIn(BaseModel):
    case_id: str = Field(..., max_length=40)
    verdict: str = Field(..., pattern="^(pass|fail|needs_review|blocked)$")
    note: str = Field("", max_length=500)


class DemoIn(BaseModel):
    label: Optional[str] = Field(None, max_length=60)


ERR = {s: {"model": ErrorResponse} for s in (401, 403, 404, 409, 413, 415, 422, 429, 500, 502, 503, 504)}


# ------------------------------------------------------------------ infra
_rate: Dict[str, deque] = defaultdict(deque)
_rate_lock = threading.Lock()


def rate_limit(request: Request, bucket: str, per_min: int) -> None:
    ip = request.client.host if request.client else "local"
    key = f"{bucket}:{ip}"
    now = time.monotonic()
    with _rate_lock:
        q = _rate[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= per_min:
            retry = int(60 - (now - q[0])) + 1
            raise ApiError(429, "RATE_LIMITED", f"请求过于频繁，请 {retry} 秒后重试 / too many requests", {"bucket": bucket}, {"Retry-After": str(retry)})
        q.append(now)


def get_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def _err(request: Request, status: int, code: str, message: str, details=None, headers=None) -> JSONResponse:
    h = {"X-Request-Id": _rid(request)}
    h.update(headers or {})
    return JSONResponse({"error": {"code": code, "message": message, "requestId": _rid(request), "details": details}}, status_code=status, headers=h)


@app.exception_handler(ApiError)
async def _api_error(request: Request, exc: ApiError):
    return _err(request, exc.status, exc.code, exc.message, exc.details, exc.headers)


@app.exception_handler(RequestValidationError)
async def _validation(request: Request, exc: RequestValidationError):
    details = [{"loc": [str(x) for x in e.get("loc", [])], "msg": e.get("msg")} for e in exc.errors()]
    return _err(request, 422, "VALIDATION_ERROR", ERROR_CODES["VALIDATION_ERROR"][1], details)


@app.exception_handler(StarletteHTTPException)
async def _http(request: Request, exc: StarletteHTTPException):
    code = {404: "NOT_FOUND", 405: "VALIDATION_ERROR"}.get(exc.status_code, "INTERNAL")
    return _err(request, exc.status_code, code, str(exc.detail))


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    log.exception("unhandled error rid=%s", _rid(request))
    return _err(request, 500, "INTERNAL", ERROR_CODES["INTERNAL"][1])


@app.middleware("http")
async def _request_id(request: Request, call_next):
    rid = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:16]
    if not rid.replace("-", "").isalnum() or len(rid) > 64:
        rid = uuid.uuid4().hex[:16]
    request.state.request_id = rid
    t0 = time.perf_counter()
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > get_settings().max_upload_bytes + 64 * 1024:
        return _err(request, 413, "PAYLOAD_TOO_LARGE", ERROR_CODES["PAYLOAD_TOO_LARGE"][1])
    response = await call_next(request)
    response.headers["X-Request-Id"] = rid
    # sanitized access log: no query string, no body, no tokens
    log.info("%s %s %s %dms rid=%s", request.method, request.url.path, response.status_code, int((time.perf_counter() - t0) * 1000), rid)
    return response


@app.on_event("startup")
def _startup():
    s = get_settings()
    s.files_dir.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        migrate(conn)
        kb_file = json.loads(kbmod.KNOWLEDGE.read_text(encoding="utf-8"))["kb_version"]
        row = conn.execute("SELECT value FROM kb_meta WHERE key='kb_version'").fetchone()
        ver_row = conn.execute("SELECT value FROM kb_meta WHERE key='verification_checked_at'").fetchone()
        ver_file = json.loads(kbmod.VERIFICATION.read_text(encoding="utf-8")).get("checked_at") if kbmod.VERIFICATION.exists() else ""
        if not row or row[0] != kb_file or not ver_row or ver_row[0] != (ver_file or ""):
            log.info("seeding knowledge base %s", kb_file)
            kbmod.seed(conn)
        if not conn.execute("SELECT 1 FROM kb_meta WHERE key='internal_token'").fetchone():
            conn.execute("INSERT INTO kb_meta(key, value) VALUES ('internal_token', ?)", (secrets.token_urlsafe(24),))
        kbmod.load(conn, force=True)
    finally:
        conn.close()


def _demo_id_for_request(conn, x_demo_token: Optional[str], x_internal_token: Optional[str], x_demo_id: Optional[str]) -> Optional[str]:
    if x_internal_token:
        row = conn.execute("SELECT value FROM kb_meta WHERE key='internal_token'").fetchone()
        if not row or not secrets.compare_digest(row[0], x_internal_token):
            raise ApiError(401, "UNAUTHORIZED", "内部令牌无效 / invalid internal token")
        return x_demo_id or None
    if x_demo_token:
        return judge.demo_from_token(conn, x_demo_token)["id"]
    return None


class ProbeIn(BaseModel):
    prompt: str = Field("只回复 SAIG OK", max_length=60, description="固定的连通性探测语句，只能是这一句或其英文版")


@app.post("/api/v1/llm/probe", tags=["llm"], responses=ERR,
          summary="经本后端向 SAIG 发送一次连通性探测（1 次真实调用，需评委演示令牌，限频）")
def llm_probe(body: ProbeIn, request: Request, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    judge.demo_from_token(conn, x_demo_token)          # judge demo session only: this is a paid call
    rate_limit(request, "llm_probe", 3)
    if body.prompt not in ("只回复 SAIG OK", "Reply with exactly: SAIG OK"):
        raise ApiError(422, "VALIDATION_ERROR", "只允许固定的探测语句 / only the fixed probe prompt is allowed", {"field": "prompt"})
    rid = _rid(request)
    try:
        res = llm.chat([{"role": "user", "content": body.prompt}], purpose="probe", request_id=rid, max_tokens=20)
    except llm.LLMError as e:
        code = {"not_configured": 503, "disabled": 503, "busy": 429, "rate_limited_local": 429, "rate_limited": 429,
                "timeout": 504}.get(e.category, 502)
        err = {503: "SERVICE_UNAVAILABLE", 429: "RATE_LIMITED", 504: "UPSTREAM_TIMEOUT"}.get(code, "UPSTREAM_FAILED")
        raise ApiError(code, err, f"SAIG 调用失败：{e.category} / SAIG call failed: {e.category}",
                       {"category": e.category, "upstreamStatus": e.status, "upstreamId": e.upstream_id, "state": llm.status()["state"]})
    return {"reply": res.text.strip(), "ok": res.text.strip() == "SAIG OK", "model": res.model, "requestId": res.request_id,
            "upstreamId": res.upstream_id, "latencyMs": res.latency_ms, "attempts": res.attempts,
            "usage": res.usage, "status": llm.status()["state"]}


@app.get("/api/v1/llm/calls", tags=["llm"], summary="SAIG 调用记录（脱敏：无密钥、提示词只存哈希与长度；需评委演示令牌）")
def llm_calls(limit: int = Query(30, ge=1, le=200), conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    judge.demo_from_token(conn, x_demo_token)
    rows = conn.execute("SELECT id, created_at, purpose, model, request_id, upstream_id, status, category, attempts, latency_ms, "
                        "prompt_chars, usage_json FROM llm_calls ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    total = conn.execute("SELECT count(*), sum(category='ok') FROM llm_calls").fetchone()
    return {"items": [{**dict(r), "usage": json.loads(r["usage_json"] or "{}")} for r in rows],
            "total": total[0], "ok": total[1] or 0, "state": llm.status()}


def _require_admin(x_admin_token: Optional[str]) -> None:
    s = get_settings()
    if not s.admin_token:
        raise ApiError(403, "FORBIDDEN", "管理接口未启用（未配置 ADMIN_TOKEN）/ admin API disabled")
    if not x_admin_token or not secrets.compare_digest(x_admin_token, s.admin_token):
        raise ApiError(401, "UNAUTHORIZED", "管理令牌无效 / invalid admin token")


# ------------------------------------------------------------------ system
@app.get("/api/v1/health", tags=["system"])
def health():
    s = get_settings()
    return {"status": "ok", "service": "jiangan-guide-api", "version": s.version, "env": s.env, "git": s.git_sha, "time": now_iso()}


@app.get("/api/v1/ready", tags=["system"], responses={503: {"model": ErrorResponse}})
def ready(conn=Depends(get_conn)):
    s = get_settings()
    checks: Dict[str, Any] = {}
    ok = True
    try:
        conn.execute("SELECT 1").fetchone()
        checks["database"] = {"state": "ok", "engine": f"sqlite {__import__('sqlite3').sqlite_version}", "schema": schema_version(conn), "file": s.db_path.name}
    except Exception as exc:  # pragma: no cover
        ok = False
        checks["database"] = {"state": "error", "detail": type(exc).__name__}
    kb = kbmod.load(conn)
    ver = dict(conn.execute("SELECT key, value FROM kb_meta").fetchall())
    ev_ok = conn.execute("SELECT count(*) FROM evidence WHERE verify_ok=1").fetchone()[0]
    ev_all = conn.execute("SELECT count(*) FROM evidence").fetchone()[0]
    checks["knowledge"] = {"state": "ok" if kb.facts else "empty", "version": kb.version, "buildings": len(kb.buildings), "facts": len(kb.facts),
                           "sources": len(kb.sources), "evidence": ev_all, "evidence_verified_online": ev_ok,
                           "verified_at": ver.get("verification_checked_at") or None}
    if not kb.facts:
        ok = False
    checks["asr"] = speech.asr_status()
    checks["tts"] = speech.tts_status()
    hb = ver.get("worker_heartbeat")
    alive = bool(hb and hb > now_iso(-20))
    checks["worker"] = {"state": "alive" if alive else "not_running", "heartbeat": hb}
    saig = llm.status()
    if saig["state"] in ("real", "configured_unchecked", "upstream_error"):
        who = f"{saig['providerName']} {saig['model']}"
        checks["generation"] = {"state": "model", "provider": saig["providerId"], "model": saig["model"],
                                "detail": f"默认由大模型（{who}）判断问的是哪栋楼，依据该楼全部已核验事实写出回答（含拒答），服务器逐句核对证据；"
                                          "模型不可用或没有能通过核对的句子时改用规则路径，并在回答 generation.path 标明 / "
                                          f"by default the model ({saig['provider'].split(' (')[0]} {saig['model']}) reads the question and writes the answer from "
                                          "every reviewed fact of the building, each sentence checked against the evidence; otherwise the rule path answers, marked in generation.path"}
    else:
        checks["generation"] = {"state": "template", "detail": "回答由已核验事实的审定陈述句组成，未调用大模型 / answers are composed from reviewed fact statements; no LLM"}
    checks["external"] = {
        "saig_llm_gateway": saig,
        "volcengine_tts": volc_tts.status(),
        "volcengine_asr": {"state": "configured_unused" if s.volc_tts_configured else "not_configured",
                           "detail": "本版本不调用豆包语音识别，识别用本机 faster-whisper。2026-12-19 用同一 API Key 实测录音文件识别极速版"
                                     "（resource volc.bigasr.auc_turbo）返回 403 45000030 requested resource not granted（见 evidence/volc/probe.json） / "
                                     "Doubao ASR is not used: on 2026-12-19 the same key was refused that resource",
                           "env": ["VOLC_TTS_API_KEY"]},
    }
    body = {"status": "ready" if ok else "not_ready", "env": s.env, "version": s.version, "git": s.git_sha, "checks": checks}
    return JSONResponse(body, status_code=200 if ok else 503)


# ------------------------------------------------------------------ buildings / narrations / sources
@app.get("/api/v1/buildings", tags=["buildings"])
def list_buildings(q: Optional[str] = Query(None, max_length=60, description="按中英文名称/别名检索"), conn=Depends(get_conn)):
    kb = kbmod.load(conn)
    items = [building_summary(kb, b) for b in kb.buildings.values()]
    if q:
        from .retrieval import find_buildings
        from .textnorm import norm
        mentions, other, generic = find_buildings(kb, q)
        ids = [m["building_id"] for m in mentions] or generic
        nq = norm(q)
        ids += [b["id"] for b in kb.buildings.values() if nq and (nq in norm(b["name_zh"]) or nq in norm(b["search_alias_en"]))]
        items = [i for i in items if i["id"] in ids]
        return {"items": items, "total": len(items), "query": q, "outOfScope": other}
    return {"items": items, "total": len(items), "kbVersion": kb.version,
            "note": "英文名称为检索别名，不是官方译名；建筑图片为 AI 示意，非历史照片。"}


@app.get("/api/v1/buildings/{building_id}", tags=["buildings"], responses=ERR)
def get_building(building_id: str, conn=Depends(get_conn)):
    return building_detail(kbmod.load(conn), building_id)


@app.get("/api/v1/narrations", tags=["buildings"], responses=ERR)
def get_narration(building_id: str = Query(..., max_length=40), lang: str = Query("zh", pattern="^(zh|en)$"), conn=Depends(get_conn)):
    return narration(conn, building_id, lang)


@app.get("/api/v1/sources", tags=["sources"])
def list_sources(conn=Depends(get_conn)):
    kb = kbmod.load(conn)
    out = []
    for s in kb.sources.values():
        evs = [e for e in kb.evidence.values() if e["source_id"] == s["id"]]
        bids = sorted({f.building_id for f in kb.facts.values() if any(kb.evidence[e]["source_id"] == s["id"] for e in f.evidence_ids)},
                      key=lambda b: kb.buildings[b]["seq"])
        out.append({**{k: s[k] for k in ("id", "title", "title_en", "org", "platform", "url", "published_at", "published_note", "kind", "reuse_note",
                                          "verified_at", "page_sha256", "verify_ok")},
                    "evidence_count": len(evs), "buildings": bids})
    return {"items": out, "total": len(out), "kbVersion": kb.version}


@app.get("/api/v1/sources/{source_id}", tags=["sources"], responses=ERR)
def get_source(source_id: str, conn=Depends(get_conn)):
    kb = kbmod.load(conn)
    s = kb.sources.get(source_id)
    if not s:
        raise ApiError(404, "NOT_FOUND", "出处不存在 / source not found")
    evs = []
    for e in kb.evidence.values():
        if e["source_id"] != source_id:
            continue
        fs = [f for f in kb.facts.values() if e["id"] in f.evidence_ids]
        evs.append({"id": e["id"], "locator": e["locator"], "excerpt": e["excerpt"], "verified_at": e["verified_at"], "verify_ok": e["verify_ok"],
                    "excerpt_sha256": e["excerpt_sha256"],
                    "facts": [{"id": f.id, "building_id": f.building_id, "attribute": f.attribute, "value": f.value,
                               "label_zh": LABELS.get(f.attribute, (f.attribute, f.attribute))[0],
                               "label_en": LABELS.get(f.attribute, (f.attribute, f.attribute))[1],
                               "statement_zh": f.statement_zh, "statement_en": f.statement_en} for f in fs]})
    return {**{k: s[k] for k in s}, "evidence": evs, "kbVersion": kb.version}


# ------------------------------------------------------------------ questions / conversations
@app.post("/api/v1/questions", tags=["qa"], response_model=AnswerOut, response_model_exclude_none=False, responses=ERR)
def post_question(body: QuestionIn, request: Request, conn=Depends(get_conn),
                  x_conversation_token: Optional[str] = Header(None), idempotency_key: Optional[str] = Header(None, max_length=120),
                  x_demo_token: Optional[str] = Header(None), x_internal_token: Optional[str] = Header(None), x_demo_id: Optional[str] = Header(None)):
    if not x_internal_token:
        rate_limit(request, "qa", get_settings().rate_limit_per_min)
    if not body.question.strip():
        raise ApiError(422, "VALIDATION_ERROR", "问题不能为空 / question must not be blank", {"field": "question"})
    demo_id = _demo_id_for_request(conn, x_demo_token, x_internal_token, x_demo_id)
    if body.transcript_id and not conn.execute("SELECT 1 FROM transcript WHERE id=?", (body.transcript_id,)).fetchone():
        raise ApiError(422, "VALIDATION_ERROR", "转写记录不存在 / unknown transcript_id", {"field": "transcript_id"})
    try:
        return qa.ask(conn, question=body.question.strip(), lang=body.lang, building_id=body.building_id, conversation_id=body.conversation_id,
                      conversation_token=x_conversation_token, input_mode=body.input_mode, transcript_id=body.transcript_id,
                      idempotency_key=idempotency_key, demo_id=demo_id, focus_building_id=body.focus_building_id,
                      engine=body.engine, request_id=_rid(request))
    except ApiError:
        raise
    except Exception as exc:
        log.exception("qa failure rid=%s", _rid(request))
        raise ApiError(503, "SERVICE_UNAVAILABLE", "问答服务暂不可用，请重试（不是“暂无确切资料”）/ QA unavailable, please retry",
                       {"status": "unavailable", "reason": type(exc).__name__})


@app.get("/api/v1/conversations/{conversation_id}", tags=["qa"], responses=ERR)
def get_conversation(conversation_id: str, conn=Depends(get_conn), x_conversation_token: Optional[str] = Header(None)):
    return qa.conversation_view(conn, conversation_id, x_conversation_token)


@app.delete("/api/v1/conversations/{conversation_id}", tags=["qa"], responses=ERR)
def delete_conversation(conversation_id: str, conn=Depends(get_conn), x_conversation_token: Optional[str] = Header(None)):
    qa.get_conversation(conn, conversation_id, x_conversation_token)
    conn.execute("DELETE FROM conversation WHERE id=?", (conversation_id,))
    return {"deleted": conversation_id}


# ------------------------------------------------------------------ speech
@app.post("/api/v1/speech/transcribe", tags=["speech"], responses=ERR)
async def transcribe(request: Request, file: UploadFile = File(..., description="录音（webm/ogg/wav/mp4/mp3，≤8MB，≤60 秒）"),
                     lang: str = Form("auto", pattern="^(auto|zh|en)$"), x_demo_token: Optional[str] = Header(None)):
    rate_limit(request, "speech", get_settings().speech_rate_limit_per_min)
    data = await file.read(get_settings().max_upload_bytes + 1)
    conn = connect()
    try:
        demo_id = judge.demo_from_token(conn, x_demo_token)["id"] if x_demo_token else None
        import anyio
        res = await anyio.to_thread.run_sync(lambda: speech.transcribe(data, lang))
        tid = "tr_" + uuid.uuid4().hex[:20]
        conn.execute("INSERT INTO transcript(id, lang, text, duration_ms, engine, model, audio_sha256, audio_persisted, latency_ms, demo_id, created_at)"
                     " VALUES (?,?,?,?,?,?,?,0,?,?,?)",
                     (tid, res["language"], res["text"], res["durationMs"], res["engine"], res["model"], res["audioSha256"], res["latencyMs"], demo_id, now_iso()))
    finally:
        conn.close()
    return {"transcriptId": tid, **res, "empty": not res["text"], "audioPersisted": False,
            "retention": "原始录音仅在识别期间存于服务器临时文件，识别结束立即删除；只保存文字转写与音频哈希。"}


@app.post("/api/v1/speech/synthesize", tags=["speech"], responses=ERR)
def synthesize(body: SynthesizeIn, request: Request, conn=Depends(get_conn), x_conversation_token: Optional[str] = Header(None)):
    rate_limit(request, "speech", get_settings().speech_rate_limit_per_min)
    if body.kind == "narration":
        if not body.building_id:
            raise ApiError(422, "VALIDATION_ERROR", "narration 需要 building_id", {"field": "building_id"})
        return synthesize_narration(conn, body.building_id, body.lang)
    if body.kind == "answer":
        if not body.turn_id:
            raise ApiError(422, "VALIDATION_ERROR", "answer 需要 turn_id", {"field": "turn_id"})
        t = conn.execute("SELECT * FROM turn WHERE id=?", (body.turn_id,)).fetchone()
        if not t:
            raise ApiError(404, "NOT_FOUND", "回答不存在 / turn not found")
        qa.get_conversation(conn, t["conversation_id"], x_conversation_token)
        claims = [c["text"] for c in json.loads(t["response_json"])["claims"]]
        return synthesize_texts(conn, "answer", t["answer_lang"], claims, f"answer-{t['id']}.wav")
    if not body.text or not body.text.strip():
        raise ApiError(422, "VALIDATION_ERROR", "text 不能为空", {"field": "text"})
    return synthesize_texts(conn, "text", body.lang, [body.text.strip()], "speech.wav")


@app.get("/api/v1/audio/{audio_id}", tags=["speech"], responses={200: {"content": {"audio/wav": {}}}, **ERR})
def get_audio(audio_id: str, conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM audio WHERE id=?", (audio_id,)).fetchone()
    if not row or not Path(row["path"]).exists():
        raise ApiError(404, "NOT_FOUND", "音频不存在或已过期清理 / audio not found or expired")
    return FileResponse(row["path"], media_type=row["mime"], filename=row["filename"],
                        headers={"X-Content-SHA256": row["sha256"], "ETag": f'"{row["sha256"]}"', "Cache-Control": "private, max-age=3600"})


@app.get("/api/v1/audio/{audio_id}/meta", tags=["speech"], responses=ERR)
def get_audio_meta(audio_id: str, conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM audio WHERE id=?", (audio_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "音频不存在 / audio not found")
    return audio_view(row, cached=True)


# ------------------------------------------------------------------ jobs
def _job_for(conn, job_id: str, x_demo_token: Optional[str]):
    row = conn.execute("SELECT * FROM job WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "任务不存在 / job not found")
    if row["demo_id"]:
        judge.check_owner(judge.demo_from_token(conn, x_demo_token), row["demo_id"])
    return row


@app.get("/api/v1/jobs/{job_id}", tags=["jobs"], responses=ERR)
def get_job(job_id: str, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    return jobs.view(_job_for(conn, job_id, x_demo_token))


@app.post("/api/v1/jobs/{job_id}/cancel", tags=["jobs"], responses=ERR)
def cancel_job(job_id: str, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    _job_for(conn, job_id, x_demo_token)
    state = jobs.cancel(conn, job_id)
    return {"id": job_id, "state": state}


# ------------------------------------------------------------------ judge
OVERVIEW = {
    "case": "#23", "title": "江岸老街故事讲解智能体", "brand": "江岸听街", "client": "江岸区墨以文化", "track": "T04 文化创意与内容", "difficulty": "B · 60 分",
    "pain": "游客站在老房子前，想听一个靠谱的故事：现有讲解常无出处、真假难辨，资料不足时还会被“编”出来。",
    "must_answer": ["覆盖 10 栋老建筑的问答，支持语音", "每条史实标出处，没把握就说“暂无确切资料”", "中英文都可"],
    "deliverables": ["可用的问答页", "出处清单", "现场演示 5 分钟＋5 张关键截图"],
    "rubric": [["导师 20 问答对 ≥17 问", 35], ["每条史实有出处", 30], ["不编造", 20], ["说明完整", 15]],
    "redlines": ["不编造史实、不戏说历史人物"],
    "scope_done": ["十栋建筑目录、中英讲解：讲稿由大模型依据已核验事实写出、服务器逐句核对出处（模型不可用时用预写讲稿并标明）；豆包云端 TTS 朗读（失败回落本机语音），可暂停/±15 秒/调速",
                   "中英文文字与语音问答（本机 Whisper 识别 → 编辑确认 → 大模型读题并写答、服务器逐句核对 → 朗读）；模型不可用时走规则路径并标明",
                   "逐句引用与出处详情（原文短摘、定位、在线核验时间）", "暂无确切资料拒答、同名消歧、跨楼切换、错误前提纠正、来源冲突拒答",
                   "评委页：盲测批量执行→冻结→独立评分→人工复核→导出 JSON/CSV/打印报告"],
    "not_done": ["大模型、云端 TTS 是否真实可用以右侧“当前状态”为准（真实可用 / 已配置未调用 / 上游故障 / 未配置）",
                 "豆包云端语音识别未开通（同一 Key 返回 403），识别用本机 Whisper",
                 "线上静态版只回放旧版的冻结回答，不连后端、不调用模型", "建筑图片为 AI 示意，不是历史照片"],
    "script": [
        {"minute": "0:00–1:00", "screen": "01 建筑目录", "action": "从十栋建筑选巴公房子", "path": "/"},
        {"minute": "1:00–2:00", "screen": "02 沉浸讲解播放器", "action": "试听讲解，检查暂停与切换", "path": "/b/bagong"},
        {"minute": "2:00–3:00", "screen": "03 中英语音问答", "action": "中英文各问一题", "path": "/b/bagong/ask"},
        {"minute": "3:00–4:00", "screen": "04 出处详情", "action": "点开脚注核对来源", "path": "/sources/S-WH-BAGONG?evidence=E-BG-HIST-1"},
        {"minute": "4:00–5:00", "screen": "05 暂无确切资料", "action": "问谁铺了第一块砖，观察拒答", "path": "/b/bagong/ask?q=第一块砖是谁铺的？"},
    ],
}


@app.get("/api/v1/judge/overview", tags=["judge"])
def judge_overview(conn=Depends(get_conn)):
    r = ready(conn)
    return {**OVERVIEW, "status": json.loads(r.body), "materials": ["questions.csv", "answer-key.csv", "cases.json", "sources.json", "kit.zip"]}


@app.get("/api/v1/judge/cases", tags=["judge"])
def judge_cases():
    """评委材料中的 20 道用例（含预期，供评委对照；问答服务从不读取）。"""
    cases = evaluator.load_cases()
    out = []
    for c in cases:
        b = None
        for bid, names in (("bagong", ["巴公", "Bagong"]), ("deming", ["德明", "Déming"]), ("jingming", ["景明", "Jingming"]), ("xintai", ["新泰", "Xintai"]),
                           ("zanyu", ["赞育", "Zanyu"]), ("telephone", ["电话局", "Telephone"]), ("citibank", ["花旗", "Citibank"]), ("hsbc", ["汇丰", "HSBC"]),
                           ("yokohama", ["横滨", "Yokohama"]), ("catholic", ["天主堂", "Catholic"])):
            if any(n in c["input"] for n in names):
                b = bid
                break
        kind = "refusal" if "拒答" in c["tag"] else ("year" if "年" in c["input"] and "建成" in c["input"] else
                                                     "address" if "地址" in c["input"] else "level" if "level" in c["input"] else "floors" if "floors" in c["input"] else "other")
        out.append({"id": c["id"], "language": "en" if c["tag"].startswith("English") else "zh", "tag": c["tag"], "building_id": b, "type": kind,
                    "input": c["input"], "expected": c["expected"], "source": c["source"], "url": c["url"], "automatable": True})
    return {"items": out, "total": len(out), "note": "建筑与题型标签仅用于评委页筛选，由评委材料文本生成；问答服务从不读取本表。"}


@app.get("/api/v1/judge/materials/{name}", tags=["judge"], responses=ERR)
def judge_material(name: str):
    allowed = {"kit.zip": ("application/zip", ROOT / "docs" / "kit.zip"), "questions.csv": ("text/csv", evaluator.FIXTURES / "questions.csv"),
               "answer-key.csv": ("text/csv", evaluator.FIXTURES / "answer-key.csv"), "cases.json": ("application/json", evaluator.FIXTURES / "cases.json"),
               "sources.json": ("application/json", evaluator.FIXTURES / "sources.json"),
               "sources-list.md": ("text/markdown", ROOT / "docs" / "sources-list.md")}
    if name not in allowed or not allowed[name][1].exists():
        raise ApiError(404, "NOT_FOUND", "材料不存在 / material not found")
    mime, path = allowed[name]
    import hashlib
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return FileResponse(path, media_type=mime, filename=name, headers={"X-Content-SHA256": digest, "ETag": f'"{digest}"'})


@app.post("/api/v1/judge/demos", tags=["judge"], status_code=201)
def create_demo(body: DemoIn, request: Request, conn=Depends(get_conn)):
    rate_limit(request, "demo", 20)
    return judge.create_demo(conn, body.label)


@app.get("/api/v1/judge/demos/{demo_id}", tags=["judge"], responses=ERR)
def get_demo(demo_id: str, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    judge.check_owner(d, demo_id)
    return judge.demo_state(conn, d)


@app.delete("/api/v1/judge/demos/{demo_id}", tags=["judge"], responses=ERR)
def reset_demo(demo_id: str, confirm: str = Query(..., description="必须为 RESET，防误操作"), conn=Depends(get_conn),
               x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    judge.check_owner(d, demo_id)
    if confirm != "RESET":
        raise ApiError(422, "VALIDATION_ERROR", "需 confirm=RESET 确认，只清除本次演示数据 / confirm=RESET required", {"field": "confirm"})
    return judge.reset_demo(conn, d)


@app.post("/api/v1/judge/materials", tags=["judge"], status_code=201, responses=ERR)
async def upload_material(file: UploadFile = File(..., description="UTF-8 CSV：id,language,question（≤256KB，≤200 题）"),
                          x_demo_token: Optional[str] = Header(None)):
    data = await file.read(256 * 1024 + 1)
    conn = connect()
    try:
        d = judge.demo_from_token(conn, x_demo_token)
        return judge.import_material(conn, d, file.filename or "material.csv", data)
    finally:
        conn.close()


@app.post("/api/v1/judge/runs", tags=["judge"], status_code=202, responses=ERR)
def create_run(body: RunIn, request: Request, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None),
               idempotency_key: Optional[str] = Header(None, max_length=120)):
    d = judge.demo_from_token(conn, x_demo_token)
    rate_limit(request, "runs", 30)
    return judge.create_run(conn, d, body.suite, body.case_ids, body.questions, idempotency_key, engine=body.engine)


@app.get("/api/v1/judge/runs", tags=["judge"], responses=ERR)
def list_runs(conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    rows = conn.execute("SELECT r.*, j.status AS job_status, j.progress, j.total FROM eval_run r LEFT JOIN job j ON j.id=r.job_id "
                        "WHERE r.demo_id=? ORDER BY r.created_at DESC", (d["id"],)).fetchall()
    return {"items": [{"id": r["id"], "suite": r["suite"], "status": r["status"], "createdAt": r["created_at"], "frozenAt": r["frozen_at"],
                       "jobId": r["job_id"], "jobStatus": r["job_status"], "progress": r["progress"], "total": r["total"]} for r in rows]}


@app.get("/api/v1/judge/runs/{run_id}", tags=["judge"], responses=ERR)
def get_run(run_id: str, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    return judge.run_view(conn, run_id, d, include_expected=True)


@app.post("/api/v1/judge/runs/{run_id}/score", tags=["judge"], responses=ERR)
def score_run(run_id: str, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    return judge.score_run(conn, run_id, d)


@app.post("/api/v1/judge/runs/{run_id}/reviews", tags=["judge"], responses=ERR)
def review_run(run_id: str, body: ReviewIn, conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    return judge.review(conn, run_id, d, body.case_id, body.verdict, body.note)


@app.get("/api/v1/judge/runs/{run_id}/report", tags=["judge"], responses={200: {"content": {"application/json": {}, "text/csv": {}, "text/html": {}}}, **ERR})
def run_report(run_id: str, format: str = Query("json", pattern="^(json|csv|html)$"), conn=Depends(get_conn), x_demo_token: Optional[str] = Header(None)):
    d = judge.demo_from_token(conn, x_demo_token)
    view = judge.run_view(conn, run_id, d, include_expected=True)
    s = get_settings()
    meta = {"case": "#23 江岸老街故事讲解智能体", "generated_at": now_iso(), "env": view["env"], "version": s.version, "git": s.git_sha,
            "run_id": run_id, "suite": view["suite"], "frozen_at": view["frozenAt"], "note": judge.REPORT_HEADER_NOTE,
            "mode": "real-local：本机真实服务（SQLite、本机 Whisper ASR、macOS 系统 TTS），非沙箱、非预录。"}
    rows = judge.report_rows(view)
    fname = f"jiangan-guide-{run_id}"
    if format == "json":
        payload = json.dumps({"meta": meta, "summary": view["summary"], "items": rows, "raw": view["items"]}, ensure_ascii=False, indent=1)
        return Response(payload, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{fname}.json"'})
    if format == "csv":
        buf = io.StringIO()
        buf.write("\ufeff# " + judge.REPORT_HEADER_NOTE + "\n")
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["case_id"])
        w.writeheader()
        for r in rows:
            w.writerow(r)
        return Response(buf.getvalue().encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}.csv"'})
    import html as h
    trs = "".join(
        f"<tr><td>{h.escape(r['case_id'])}</td><td>{h.escape(r['language'])}</td><td>{h.escape(r['question'])}</td><td>{h.escape(r['status'] or '')}</td>"
        f"<td>{h.escape(r['answer'] or '')}</td><td>{h.escape(r['expected'])}</td><td>{''.join(f'<a href={h.escape(u)!r}>{h.escape(u[:40])}…</a> ' for u in r['citation_urls'].split())}</td>"
        f"<td class={r['auto_verdict']}>{r['auto_verdict']}</td><td>{h.escape(r['auto_basis'])}</td><td>{h.escape(r['human_verdict'])} {h.escape(r['human_note'])}</td><td>{r['latency_ms']}</td></tr>"
        for r in rows)
    sm = view["summary"]
    doc = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{fname}</title>
<style>body{{font:13px/1.5 -apple-system,"PingFang SC",sans-serif;margin:24px;color:#32251d}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #d9cbbb;padding:4px 6px;vertical-align:top}}
th{{background:#f3e8d9}}.pass{{color:#2f6b3a}}.fail{{color:#a12d1c}}.note{{background:#fff4e5;padding:8px;border-left:4px solid #963d22}}@media print{{a{{color:inherit}}}}</style>
<h1>江岸听街 · #23 评测报告</h1><p class="note">{h.escape(judge.REPORT_HEADER_NOTE)}</p>
<p>运行 {run_id} · 冻结于 {view['frozenAt']} · 环境 {h.escape(json.dumps(view['env'], ensure_ascii=False))} · 版本 {s.version} ({s.git_sha})</p>
<p>共 {sm['total']} 题 · 已执行 {sm['executed']} · 自动客观项通过 {sm['pass']} · 未通过 {sm['fail']} · 阻塞 {sm['blocked']} · 待人工 {sm['needs_review']} · 未测 {sm['untested']} ·
已人工复核 {sm['human_reviewed']} · 拒答 {sm['unknown_answers']} · 错误拒答 {sm['wrong_refusals']} · 平均延迟 {sm['avg_latency_ms']} ms</p>
<table><tr><th>题号</th><th>语言</th><th>问题</th><th>状态</th><th>回答</th><th>预期（评委材料）</th><th>引用</th><th>自动判定</th><th>判定依据</th><th>人工复核</th><th>ms</th></tr>{trs}</table></html>"""
    return HTMLResponse(doc, headers={"Content-Disposition": f'inline; filename="{fname}.html"'})


# ------------------------------------------------------------------ admin
@app.post("/api/v1/admin/cleanup", tags=["admin"], responses=ERR)
def admin_cleanup(conn=Depends(get_conn), x_admin_token: Optional[str] = Header(None)):
    _require_admin(x_admin_token)
    from .main_services import cleanup_files
    return cleanup_files(conn)


@app.post("/api/v1/admin/prewarm", tags=["admin"], status_code=202, responses=ERR)
def admin_prewarm(conn=Depends(get_conn), x_admin_token: Optional[str] = Header(None)):
    _require_admin(x_admin_token)
    with tx(conn):
        jid = jobs.enqueue(conn, "tts.prewarm", {}, max_attempts=2)
    return {"jobId": jid}
