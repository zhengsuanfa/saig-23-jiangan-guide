"""SAIG model gateway: the one place the server talks to a large language model.

- Configuration is read once from the environment / the gitignored .env (variable names only in .env.example):
  SAIG_BASE_URL, SAIG_API_KEY, SAIG_MODEL, plus optional tuning variables listed in LLMConfig.
- The API key is held only in this process; it is never logged, returned, stored or sent anywhere but the gateway.
- Every call goes through `chat()`: bounded timeout, process-wide concurrency cap, local per-minute rate limit,
  error classes (auth / forbidden / rate_limited / upstream / timeout / network / bad_response / schema),
  bounded retries with backoff (401/403 and 4xx are never retried), our requestId sent as X-Request-Id and the
  gateway's own id recorded, and a redacted record of the call in the llm_calls table.
- `chat_json()` adds structured output: the gateway's JSON mode when it is supported (probed, see
  scripts/saig_probe.py), schema validation, and at most `max_repairs` repair rounds; then it gives up and the caller
  falls back to the rule path.
- In the test environment the gateway is disabled unless SAIG_IN_TESTS=1, so the default test suite never makes a
  paid call. Tests reach the client logic through a fake transport instead.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from .config import get_settings

# --------------------------------------------------------------------------- configuration


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    has_key: bool
    provider: str = "saig"           # LLM_PROVIDER: saig (SAIG gateway) | ark (Volcengine Ark, 火山方舟)
    timeout_s: float = 20.0          # SAIG_TIMEOUT_S: per HTTP attempt
    budget_s: float = 40.0           # SAIG_BUDGET_S: whole call incl. retries
    max_retries: int = 2             # SAIG_MAX_RETRIES: extra attempts for 429 / 5xx / timeout / network
    max_concurrency: int = 4         # SAIG_MAX_CONCURRENCY: simultaneous gateway calls in this process
    rate_per_min: int = 60           # SAIG_RATE_LIMIT_PER_MIN: local cap on gateway calls
    json_mode: str = "json_object"   # SAIG_JSON_MODE: json_object | prompt (see scripts/saig_probe.py)
    max_repairs: int = 1             # SAIG_MAX_REPAIRS: re-asks after an invalid JSON / schema answer
    temperature: float = 0.1
    disabled_reason: Optional[str] = None

    @property
    def state(self) -> str:
        if not (self.base_url and self.has_key and self.model):
            return "not_configured"
        if self.disabled_reason:
            return "disabled"
        return "configured"


# Both providers speak OpenAI-compatible chat completions; only the address, the key's variable and the model differ.
PROVIDERS = {
    "saig": {"name": "SAIG 网关", "name_en": "SAIG gateway", "env": ["SAIG_BASE_URL", "SAIG_API_KEY", "SAIG_MODEL"]},
    "ark": {"name": "火山方舟", "name_en": "Volcengine Ark", "env": ["VOLC_ARK_API_KEY", "VOLC_ARK_MODEL", "VOLC_ARK_BASE_URL"]},
}
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-1-pro-260628"


def _provider() -> str:
    p = os.environ.get("LLM_PROVIDER", "saig").strip().lower() or "saig"
    return p if p in PROVIDERS else "saig"


def _key() -> str:
    return os.environ.get("VOLC_ARK_API_KEY" if _provider() == "ark" else "SAIG_API_KEY", "").strip()


def load_config() -> LLMConfig:
    get_settings()  # loads .env into the environment
    env = os.environ.get("APP_ENV", "development")
    provider = _provider()
    disabled = None
    if env == "test" and os.environ.get("SAIG_IN_TESTS") != "1":
        disabled = "test environment: paid gateway disabled (set SAIG_IN_TESTS=1 only in scripts/test-real.sh)"
    if os.environ.get("SAIG_DISABLED") == "1":
        disabled = "SAIG_DISABLED=1"
    if provider == "ark":
        base_url = (os.environ.get("VOLC_ARK_BASE_URL", "").strip() or ARK_BASE_URL).rstrip("/")
        model = os.environ.get("VOLC_ARK_MODEL", "").strip() or ARK_MODEL
    else:
        base_url = os.environ.get("SAIG_BASE_URL", "").strip().rstrip("/")
        model = os.environ.get("SAIG_MODEL", "").strip()
    return LLMConfig(
        base_url=base_url,
        model=model,
        has_key=bool(_key()),
        provider=provider,
        timeout_s=float(os.environ.get("SAIG_TIMEOUT_S", "20")),
        budget_s=float(os.environ.get("SAIG_BUDGET_S", "40")),
        max_retries=max(0, min(4, int(os.environ.get("SAIG_MAX_RETRIES", "2")))),
        max_concurrency=max(1, int(os.environ.get("SAIG_MAX_CONCURRENCY", "4"))),
        rate_per_min=max(1, int(os.environ.get("SAIG_RATE_LIMIT_PER_MIN", "60"))),
        json_mode=os.environ.get("SAIG_JSON_MODE", "json_object"),
        max_repairs=max(0, min(2, int(os.environ.get("SAIG_MAX_REPAIRS", "1")))),
        temperature=float(os.environ.get("SAIG_TEMPERATURE", "0.1")),
        disabled_reason=disabled,
    )


# --------------------------------------------------------------------------- errors


class LLMError(Exception):
    """category: not_configured | disabled | busy | rate_limited_local | auth | forbidden | rate_limited | bad_request |
    upstream | timeout | network | bad_response | schema"""

    def __init__(self, category: str, message: str, status: Optional[int] = None, upstream_id: Optional[str] = None):
        super().__init__(message)
        self.category = category
        self.status = status
        self.upstream_id = upstream_id


RETRYABLE = {"rate_limited", "upstream", "timeout", "network"}


def classify(status: int) -> str:
    if status == 401:
        return "auth"
    if status == 403:
        return "forbidden"
    if status == 429:
        return "rate_limited"
    if status >= 500:
        return "upstream"
    return "bad_request"


# --------------------------------------------------------------------------- limits and health


class _Limits:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sem: Optional[threading.BoundedSemaphore] = None
        self.sem_size = 0
        self.calls: List[float] = []

    def semaphore(self, n: int) -> threading.BoundedSemaphore:
        with self.lock:
            if self.sem is None or self.sem_size != n:
                self.sem, self.sem_size = threading.BoundedSemaphore(n), n
            return self.sem

    def take(self, per_min: int) -> bool:
        now = time.monotonic()
        with self.lock:
            self.calls = [t for t in self.calls if now - t < 60]
            if len(self.calls) >= per_min:
                return False
            self.calls.append(now)
            return True


LIMITS = _Limits()


@dataclass
class Health:
    last_ok_at: Optional[str] = None
    last_error_at: Optional[str] = None
    last_error: Optional[str] = None
    last_status: Optional[int] = None
    last_latency_ms: Optional[int] = None
    calls: int = 0
    failures: int = 0


HEALTH = Health()
_HEALTH_LOCK = threading.Lock()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def status() -> dict:
    """What /ready and the judge page show. real = the last call worked; upstream_error = the last call failed."""
    cfg = load_config()
    prov = PROVIDERS[cfg.provider]
    out = {"provider": f"{prov['name_en']} (OpenAI-compatible chat completions)", "providerId": cfg.provider,
           "providerName": prov["name"], "model": cfg.model or None, "env": ["LLM_PROVIDER"] + prov["env"], "json_mode": cfg.json_mode,
           "limits": {"timeout_s": cfg.timeout_s, "max_retries": cfg.max_retries, "max_concurrency": cfg.max_concurrency,
                      "rate_per_min": cfg.rate_per_min, "max_repairs": cfg.max_repairs},
           "calls_since_start": HEALTH.calls, "failures_since_start": HEALTH.failures,
           "last_ok_at": HEALTH.last_ok_at, "last_error_at": HEALTH.last_error_at, "last_error": HEALTH.last_error}
    if cfg.state != "configured":
        out["state"] = cfg.state
        out["label"] = {"not_configured": "未配置", "disabled": "已配置但本环境停用"}[cfg.state]
        if cfg.disabled_reason:
            out["detail"] = cfg.disabled_reason
        return out
    if HEALTH.last_error_at and (not HEALTH.last_ok_at or HEALTH.last_error_at >= HEALTH.last_ok_at):
        out["state"], out["label"] = "upstream_error", "上游故障"
    elif HEALTH.last_ok_at:
        out["state"], out["label"] = "real", "真实可用"
    else:
        out["state"], out["label"] = "configured_unchecked", "已配置，本次启动尚未调用"
    return out


def available() -> bool:
    return load_config().state == "configured"


# --------------------------------------------------------------------------- call log (redacted)


def _log_call(rec: dict) -> None:
    """Store a redacted record: never the key; prompts only as hash + length; the reply text truncated."""
    try:
        from . import db
        with db.db() as conn:
            conn.execute(
                "INSERT INTO llm_calls (id, created_at, purpose, model, request_id, upstream_id, status, category, attempts, "
                "latency_ms, prompt_sha256, prompt_chars, reply_excerpt, usage_json, conversation_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rec["id"], rec["created_at"], rec["purpose"], rec["model"], rec["request_id"], rec.get("upstream_id"),
                 rec.get("status"), rec["category"], rec["attempts"], rec["latency_ms"], rec["prompt_sha256"],
                 rec["prompt_chars"], (rec.get("reply") or "")[:1200], json.dumps(rec.get("usage") or {}), rec.get("conversation_id")))
    except Exception:
        pass  # the log must never break an answer


# --------------------------------------------------------------------------- the call


@dataclass
class ChatResult:
    text: str
    model: str
    request_id: str
    upstream_id: Optional[str]
    latency_ms: int
    attempts: int
    usage: Dict[str, Any] = field(default_factory=dict)


Transport = Callable[[str, dict, dict, float], Tuple[int, dict, Dict[str, str]]]


def _http_transport(url: str, headers: dict, payload: dict, timeout: float) -> Tuple[int, dict, Dict[str, str]]:
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(10.0, timeout))) as client:
        resp = client.post(url, headers=headers, json=payload)
    try:
        body = resp.json()
    except ValueError:
        body = {"_raw": resp.text[:500]}
    return resp.status_code, body, {k.lower(): v for k, v in resp.headers.items()}


_TRANSPORT: Transport = _http_transport


def set_transport(t: Optional[Transport]) -> None:
    """Tests only: replace the HTTP transport with a fake gateway."""
    global _TRANSPORT
    _TRANSPORT = t or _http_transport


def chat(messages: List[dict], *, system: Optional[str] = None, purpose: str = "chat", request_id: Optional[str] = None,
         json_mode: bool = False, max_tokens: int = 800, conversation_id: Optional[str] = None,
         sleep: Callable[[float], None] = time.sleep, deadline: Optional[float] = None) -> ChatResult:
    """deadline: time.monotonic() value by which the whole call (retries included) must end."""
    cfg = load_config()
    if cfg.state == "not_configured":
        raise LLMError("not_configured", f"{PROVIDERS[cfg.provider]['name_en']} not configured")
    if cfg.state == "disabled":
        raise LLMError("disabled", cfg.disabled_reason or "disabled")
    rid = request_id or f"req_{uuid.uuid4().hex[:16]}"
    msgs = ([{"role": "system", "content": system}] if system else []) + messages
    payload: Dict[str, Any] = {"model": cfg.model, "messages": msgs, "temperature": cfg.temperature, "max_tokens": max_tokens}
    if cfg.provider == "ark":
        payload["thinking"] = {"type": "disabled"}   # Doubao seed models think by default: slower, and not needed here
    if json_mode and cfg.json_mode == "json_object":
        payload["response_format"] = {"type": "json_object"}
    prompt_text = json.dumps(msgs, ensure_ascii=False)
    rec = {"id": f"llm_{uuid.uuid4().hex[:16]}", "created_at": _now(), "purpose": purpose, "model": cfg.model, "request_id": rid,
           "prompt_sha256": hashlib.sha256(prompt_text.encode()).hexdigest(), "prompt_chars": len(prompt_text),
           "attempts": 0, "category": "ok", "conversation_id": conversation_id}
    if not LIMITS.take(cfg.rate_per_min):
        rec.update(category="rate_limited_local", latency_ms=0)
        _log_call(rec)
        raise LLMError("rate_limited_local", "local SAIG rate limit reached")
    sem = LIMITS.semaphore(cfg.max_concurrency)
    if not sem.acquire(timeout=3.0):
        rec.update(category="busy", latency_ms=0)
        _log_call(rec)
        raise LLMError("busy", "too many concurrent SAIG calls")
    t0 = time.monotonic()
    headers = {"Authorization": f"Bearer {_key()}", "Content-Type": "application/json", "X-Request-Id": rid}
    url = f"{cfg.base_url}/chat/completions"
    err: Optional[LLMError] = None
    try:
        for attempt in range(cfg.max_retries + 1):
            rec["attempts"] = attempt + 1
            remaining = cfg.budget_s - (time.monotonic() - t0)
            if deadline is not None:
                remaining = min(remaining, deadline - time.monotonic())
            if remaining <= 1:
                err = err or LLMError("timeout", "SAIG call budget exhausted")
                break
            try:
                code, body, hdrs = _TRANSPORT(url, headers, payload, min(cfg.timeout_s, remaining))
            except httpx.TimeoutException:
                err = LLMError("timeout", "SAIG gateway timed out")
            except (httpx.TransportError, OSError) as e:
                err = LLMError("network", f"network error: {type(e).__name__}")
            else:
                upstream_id = (body.get("id") if isinstance(body, dict) else None) or hdrs.get("x-request-id")
                rec["status"], rec["upstream_id"] = code, upstream_id
                if code == 200:
                    try:
                        text = body["choices"][0]["message"]["content"] or ""
                    except (KeyError, IndexError, TypeError):
                        err = LLMError("bad_response", "unexpected response shape", code, upstream_id)
                        break
                    if payload.get("response_format") and code == 200 and not text.strip():
                        err = LLMError("bad_response", "empty reply", code, upstream_id)
                        break
                    ms = int((time.monotonic() - t0) * 1000)
                    rec.update(latency_ms=ms, reply=text, usage=body.get("usage") or {})
                    _log_call(rec)
                    with _HEALTH_LOCK:
                        HEALTH.calls += 1
                        HEALTH.last_ok_at, HEALTH.last_status, HEALTH.last_latency_ms = _now(), code, ms
                    return ChatResult(text=text, model=body.get("model") or cfg.model, request_id=rid, upstream_id=upstream_id,
                                      latency_ms=ms, attempts=attempt + 1, usage=body.get("usage") or {})
                cat = classify(code)
                if cat == "bad_request" and payload.get("response_format"):
                    # the gateway refuses JSON mode: retry once without it, the prompt still asks for JSON
                    payload.pop("response_format", None)
                    err = LLMError(cat, f"HTTP {code}", code, upstream_id)
                    continue
                err = LLMError(cat, f"HTTP {code}", code, upstream_id)
                if cat == "rate_limited":
                    ra = hdrs.get("retry-after")
                    try:
                        wait = min(8.0, float(ra)) if ra else None
                    except ValueError:
                        wait = None
                    if attempt < cfg.max_retries:
                        sleep(wait if wait is not None else 1.0 * 2 ** attempt)
                        continue
            if err.category not in RETRYABLE or attempt >= cfg.max_retries:
                break
            sleep(0.5 * 2 ** attempt)
    finally:
        sem.release()
    assert err is not None
    rec.update(category=err.category, latency_ms=int((time.monotonic() - t0) * 1000), status=err.status, upstream_id=err.upstream_id)
    _log_call(rec)
    with _HEALTH_LOCK:
        HEALTH.calls += 1
        HEALTH.failures += 1
        HEALTH.last_error_at, HEALTH.last_error, HEALTH.last_status = _now(), f"{err.category}" + (f" (HTTP {err.status})" if err.status else ""), err.status
    raise err


def _extract_json(text: str) -> Any:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{"):] if "{" in t else t
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in reply")
    return json.loads(t[start:end + 1])


def chat_json(messages: List[dict], *, system: str, validate: Callable[[Any], Any], purpose: str,
              request_id: Optional[str] = None, max_tokens: int = 800, conversation_id: Optional[str] = None,
              deadline: Optional[float] = None) -> Tuple[Any, List[ChatResult]]:
    """Ask for JSON, validate it with `validate` (raise ValueError on a bad object), repair at most max_repairs times."""
    cfg = load_config()
    results: List[ChatResult] = []
    msgs = list(messages)
    last_problem = ""
    for round_ in range(cfg.max_repairs + 1):
        res = chat(msgs, system=system, purpose=purpose if round_ == 0 else f"{purpose}:repair", request_id=request_id,
                   json_mode=True, max_tokens=max_tokens, conversation_id=conversation_id, deadline=deadline)
        results.append(res)
        try:
            return validate(_extract_json(res.text)), results
        except (ValueError, TypeError, KeyError) as e:
            last_problem = str(e)[:300]
            msgs = msgs + [{"role": "assistant", "content": res.text[:2000]},
                           {"role": "user", "content": f"上面的输出不符合要求：{last_problem}。只输出一个符合要求的 JSON 对象，不要任何其他文字。"}]
    raise LLMError("schema", f"no valid JSON after {cfg.max_repairs} repair(s): {last_problem}")
