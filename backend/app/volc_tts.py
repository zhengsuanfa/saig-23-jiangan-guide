"""Doubao speech synthesis (Volcengine, model doubao-seed-tts-3.0): the one place the server talks to the cloud TTS.

- Configuration from the environment / the gitignored .env (names only in .env.example): VOLC_TTS_API_KEY (the new
  console's single API key, sent as X-Api-Key; no app id needed), and optional VOLC_TTS_BASE_URL, VOLC_TTS_MODEL,
  VOLC_TTS_VOICE (zh), VOLC_TTS_VOICE_EN, VOLC_TTS_SAMPLE_RATE, VOLC_TTS_SPEED and the limits in VolcConfig.
- The key lives only in this process: never logged, returned, stored, or sent anywhere but the TTS endpoint.
- Request: POST {base}/{voice}/streaming with {"text", "model_id", "output_format": {"format": "pcm", "sample_rate"},
  "enable_inline_tag": false} (+ "voice_settings": {"speed"} when the speed is not 1). enable_inline_tag=false so
  brackets are read literally, never as emotion tags. The reply is JSON lines: ready -> audio(base64)* -> final; an
  error is {"event":"error","error":{type, code, message, request_id}} with HTTP 4xx/5xx.
  PCM (16-bit mono) rather than mp3: each sentence is synthesised on its own and the pieces are joined into one WAV
  with exact sentence timings, the same way as the local voice, so the synced text, seeking and +-15 s keep working.
- Every call: bounded timeout, whole-call budget, process-wide concurrency cap, local per-minute rate limit, error
  classes (auth / forbidden / rate_limited / bad_request / upstream / timeout / network / bad_response), bounded
  retries with backoff for rate_limited / upstream / timeout / network only (401/403 never retried), our request id
  sent as X-Request-Id, and a redacted record in tts_calls (text only as hash + length).
- Results are cached on disk by (model, voice, speed, sample rate, text), so the same sentence is never paid twice.
- In the test environment the provider is disabled unless VOLC_IN_TESTS=1 (only scripts/test-real.sh sets it), so
  the default suite never makes a paid call; tests reach this code through a fake transport.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

import httpx

from .config import get_settings

DEFAULT_BASE = "https://voice.cn-beijing.volces.com/api/v3/text-to-speech"
DEFAULT_MODEL = "doubao-seed-tts-3.0"
DEFAULT_VOICE_ZH = "multi_female_kefunvsheng_v3_uranus_bigtts"
DEFAULT_VOICE_EN = "multi_female_sarah_v3_uranus_bigtts"


@dataclass(frozen=True)
class VolcConfig:
    base_url: str
    model: str
    voice_zh: str
    voice_en: str
    sample_rate: int
    speed: float
    has_key: bool
    timeout_s: float = 20.0         # VOLC_TTS_TIMEOUT_S: per HTTP attempt
    budget_s: float = 45.0          # VOLC_TTS_BUDGET_S: one sentence incl. retries
    max_retries: int = 2            # VOLC_TTS_MAX_RETRIES
    max_concurrency: int = 4        # VOLC_TTS_MAX_CONCURRENCY: simultaneous requests in this process
    rate_per_min: int = 120         # VOLC_TTS_RATE_LIMIT_PER_MIN: local cap on requests
    disabled_reason: Optional[str] = None

    @property
    def state(self) -> str:
        if not self.has_key:
            return "not_configured"
        if self.disabled_reason:
            return "disabled"
        return "configured"

    def voice(self, lang: str) -> str:
        return self.voice_en if lang == "en" else self.voice_zh


def _key() -> str:
    return os.environ.get("VOLC_TTS_API_KEY", "").strip()


def load_config() -> VolcConfig:
    get_settings()  # loads .env into the environment
    disabled = None
    if os.environ.get("APP_ENV", "development") == "test" and os.environ.get("VOLC_IN_TESTS") != "1":
        disabled = "test environment: paid TTS disabled (VOLC_IN_TESTS=1 only in scripts/test-real.sh)"
    if os.environ.get("VOLC_TTS_DISABLED") == "1":
        disabled = "VOLC_TTS_DISABLED=1"
    return VolcConfig(
        base_url=os.environ.get("VOLC_TTS_BASE_URL", DEFAULT_BASE).strip().rstrip("/") or DEFAULT_BASE,
        model=os.environ.get("VOLC_TTS_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        voice_zh=os.environ.get("VOLC_TTS_VOICE", DEFAULT_VOICE_ZH).strip() or DEFAULT_VOICE_ZH,
        voice_en=os.environ.get("VOLC_TTS_VOICE_EN", DEFAULT_VOICE_EN).strip() or DEFAULT_VOICE_EN,
        sample_rate=int(os.environ.get("VOLC_TTS_SAMPLE_RATE", "24000")),
        speed=float(os.environ.get("VOLC_TTS_SPEED", "1.0")),
        has_key=bool(_key()),
        timeout_s=float(os.environ.get("VOLC_TTS_TIMEOUT_S", "20")),
        budget_s=float(os.environ.get("VOLC_TTS_BUDGET_S", "45")),
        max_retries=max(0, min(4, int(os.environ.get("VOLC_TTS_MAX_RETRIES", "2")))),
        max_concurrency=max(1, int(os.environ.get("VOLC_TTS_MAX_CONCURRENCY", "4"))),
        rate_per_min=max(1, int(os.environ.get("VOLC_TTS_RATE_LIMIT_PER_MIN", "120"))),
        disabled_reason=disabled,
    )


def available() -> bool:
    return load_config().state == "configured"


# --------------------------------------------------------------------------- errors


class TTSError(Exception):
    """category: not_configured | disabled | busy | rate_limited_local | auth | forbidden | rate_limited | bad_request |
    upstream | timeout | network | bad_response"""

    def __init__(self, category: str, message: str, status: Optional[int] = None, upstream_id: Optional[str] = None):
        super().__init__(message)
        self.category = category
        self.status = status
        self.upstream_id = upstream_id


RETRYABLE = {"rate_limited", "upstream", "timeout", "network"}


def classify(status: int, err_type: str = "") -> str:
    if status == 401:
        return "auth"
    if status == 403:
        return "forbidden"
    if status == 429 or err_type == "rate_limit_error":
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
        self.calls: list = []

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


class Health:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.last_ok_at: Optional[str] = None
        self.last_error_at: Optional[str] = None
        self.seq = 0               # order of outcomes (timestamps are only to the second)
        self.last_ok_seq = 0
        self.last_error_seq = 0
        self.last_error: Optional[str] = None
        self.requests = 0          # HTTP requests sent to the provider (what is billed is the text of the successful ones)
        self.failures = 0
        self.cache_hits = 0


HEALTH = Health()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def status() -> dict:
    """What /ready and the judge page show: real = the last request worked; upstream_error = the last one failed."""
    cfg = load_config()
    out = {"provider": "豆包语音合成（火山引擎）", "model": cfg.model, "voices": {"zh": cfg.voice_zh, "en": cfg.voice_en},
           "env": ["VOLC_TTS_API_KEY"], "format": f"pcm {cfg.sample_rate} Hz -> wav",
           "limits": {"timeout_s": cfg.timeout_s, "max_retries": cfg.max_retries, "max_concurrency": cfg.max_concurrency,
                      "rate_per_min": cfg.rate_per_min},
           "calls_since_start": HEALTH.requests, "failures_since_start": HEALTH.failures, "cache_hits_since_start": HEALTH.cache_hits,
           "last_ok_at": HEALTH.last_ok_at, "last_error_at": HEALTH.last_error_at, "last_error": HEALTH.last_error}
    if cfg.state != "configured":
        out["state"] = cfg.state
        out["label"] = {"not_configured": "未配置", "disabled": "已配置但本环境停用"}[cfg.state]
        if cfg.disabled_reason:
            out["detail"] = cfg.disabled_reason
        return out
    if HEALTH.last_error_seq and HEALTH.last_error_seq > HEALTH.last_ok_seq:
        out["state"], out["label"] = "upstream_error", "上游故障"
    elif HEALTH.last_ok_at:
        out["state"], out["label"] = "real", "真实可用"
    else:
        out["state"], out["label"] = "configured_unchecked", "已配置，本次启动尚未调用"
    return out


def _log_call(rec: dict) -> None:
    """Redacted record: never the key; the text only as hash + length."""
    try:
        from . import db
        with db.db() as conn:
            conn.execute("INSERT INTO tts_calls (id, created_at, provider, model, voice, request_id, upstream_id, status, category,"
                         " attempts, latency_ms, text_sha256, text_chars, audio_bytes, cached) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (rec["id"], rec["created_at"], "doubao", rec["model"], rec["voice"], rec["request_id"], rec.get("upstream_id"),
                          rec.get("status"), rec["category"], rec["attempts"], rec["latency_ms"], rec["text_sha256"],
                          rec["text_chars"], rec.get("audio_bytes", 0), 1 if rec.get("cached") else 0))
    except Exception:
        pass  # the log must never break playback


# --------------------------------------------------------------------------- transport

Transport = Callable[[str, dict, dict, float], Tuple[int, str, Dict[str, str]]]


def _http_transport(url: str, headers: dict, payload: dict, timeout: float) -> Tuple[int, str, Dict[str, str]]:
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(10.0, timeout))) as client:
        resp = client.post(url, headers=headers, json=payload)
    return resp.status_code, resp.text, {k.lower(): v for k, v in resp.headers.items()}


_TRANSPORT: Transport = _http_transport


def set_transport(t: Optional[Transport]) -> None:
    """Tests only: replace the HTTP transport with a fake provider."""
    global _TRANSPORT
    _TRANSPORT = t or _http_transport


def parse_stream(body: str) -> Tuple[bytes, Optional[dict], bool]:
    """JSON lines -> (audio bytes, error object or None, saw the final event)."""
    audio, err, final = bytearray(), None, False
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("data:"):
            line = line[5:].strip()
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        kind = ev.get("event")
        if kind == "audio" and ev.get("audio"):
            audio += base64.b64decode(ev["audio"])
        elif kind == "error":
            err = ev.get("error") or {"type": "unknown"}
        elif kind == "final":
            final = True
    return bytes(audio), err, final


# --------------------------------------------------------------------------- cache


def cache_key(cfg: VolcConfig, voice: str, text: str) -> str:
    return hashlib.sha256(json.dumps([cfg.model, voice, cfg.speed, cfg.sample_rate, "pcm", text], ensure_ascii=False).encode()).hexdigest()


def _cache_path(key: str) -> Path:
    return get_settings().files_dir / "tts-cache" / f"{key}.pcm"


def cleanup_cache(max_age_s: float) -> int:
    d = get_settings().files_dir / "tts-cache"
    n = 0
    if d.exists():
        for p in d.iterdir():
            if p.is_file() and time.time() - p.stat().st_mtime > max_age_s:
                p.unlink()
                n += 1
    return n


# --------------------------------------------------------------------------- the call


def synthesize_pcm(text: str, lang: str, request_id: Optional[str] = None) -> Tuple[bytes, dict]:
    """One sentence -> raw 16-bit mono PCM at cfg.sample_rate, and facts about the call (never the key)."""
    cfg = load_config()
    if cfg.state != "configured":
        raise TTSError(cfg.state, cfg.disabled_reason or "VOLC_TTS_API_KEY not configured")
    voice = cfg.voice(lang)
    key = cache_key(cfg, voice, text)
    path = _cache_path(key)
    if path.exists() and path.stat().st_size > 0:
        with HEALTH.lock:
            HEALTH.cache_hits += 1
        return path.read_bytes(), {"cached": True, "voice": voice, "model": cfg.model, "attempts": 0}
    if not LIMITS.take(cfg.rate_per_min):
        raise TTSError("rate_limited_local", "local TTS rate limit reached")
    sem = LIMITS.semaphore(cfg.max_concurrency)
    if not sem.acquire(timeout=min(cfg.budget_s, 15.0)):
        raise TTSError("busy", "too many TTS requests in progress")
    rid = request_id or uuid.uuid4().hex
    payload = {"text": text, "model_id": cfg.model, "output_format": {"format": "pcm", "sample_rate": cfg.sample_rate},
               "enable_inline_tag": False}
    if abs(cfg.speed - 1.0) > 1e-6:
        payload["voice_settings"] = {"speed": cfg.speed}
    url = f"{cfg.base_url}/{voice}/streaming"
    t0 = time.monotonic()
    attempts, last = 0, None
    rec = {"id": uuid.uuid4().hex, "created_at": _now(), "model": cfg.model, "voice": voice, "request_id": rid,
           "text_sha256": hashlib.sha256(text.encode()).hexdigest(), "text_chars": len(text)}
    try:
        while True:
            attempts += 1
            left = cfg.budget_s - (time.monotonic() - t0)
            if left <= 1:
                last = last or TTSError("timeout", "TTS budget used up")
                break
            headers = {"X-Api-Key": _key(), "Content-Type": "application/json", "X-Request-Id": rid}
            retry_after = None
            with HEALTH.lock:
                HEALTH.requests += 1
            try:
                status_code, body, rh = _TRANSPORT(url, headers, payload, min(cfg.timeout_s, left))
            except httpx.TimeoutException:
                last = TTSError("timeout", "TTS request timed out")
            except httpx.HTTPError as e:
                last = TTSError("network", f"network error: {type(e).__name__}")
            else:
                audio, err, final = parse_stream(body)
                upstream = (err or {}).get("request_id") or rh.get("x-tt-logid") or rh.get("x-request-id")
                if status_code == 200 and not err and audio:
                    if not final:
                        last = TTSError("bad_response", "stream ended without a final event", status_code, upstream)
                    else:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        tmp = path.with_suffix(f".{uuid.uuid4().hex}.part")
                        tmp.write_bytes(audio)
                        os.replace(tmp, path)
                        ms = int((time.monotonic() - t0) * 1000)
                        with HEALTH.lock:
                            HEALTH.last_ok_at = _now()
                            HEALTH.seq += 1
                            HEALTH.last_ok_seq = HEALTH.seq
                        rec.update(status=status_code, category="ok", attempts=attempts, latency_ms=ms, upstream_id=upstream,
                                   audio_bytes=len(audio))
                        _log_call(rec)
                        return audio, {"cached": False, "voice": voice, "model": cfg.model, "attempts": attempts, "latencyMs": ms,
                                       "requestId": rid, "upstreamId": upstream}
                elif err or status_code != 200:
                    etype = str((err or {}).get("type") or "")
                    cat = classify(status_code if status_code != 200 else 500, etype)
                    msg = f"{etype or 'error'} {str((err or {}).get('code') or '')} {str((err or {}).get('message') or '')[:160]}".strip()
                    last = TTSError(cat, msg, status_code, upstream)
                    try:
                        retry_after = float(rh.get("retry-after", "")) if rh.get("retry-after") else None
                    except ValueError:
                        retry_after = None
                else:
                    last = TTSError("bad_response", "no audio in the reply", status_code, upstream)
            if last.category not in RETRYABLE or attempts > cfg.max_retries:
                break
            wait = min(retry_after if retry_after is not None else 0.6 * (2 ** (attempts - 1)), 8.0)
            if time.monotonic() - t0 + wait > cfg.budget_s - 1:
                break
            time.sleep(wait)
        ms = int((time.monotonic() - t0) * 1000)
        with HEALTH.lock:
            HEALTH.failures += 1
            HEALTH.last_error_at = _now()
            HEALTH.seq += 1
            HEALTH.last_error_seq = HEALTH.seq
            HEALTH.last_error = f"{last.category}" + (f" (HTTP {last.status})" if last.status else "")
        rec.update(status=last.status, category=last.category, attempts=attempts, latency_ms=ms, upstream_id=last.upstream_id)
        _log_call(rec)
        raise last
    finally:
        sem.release()
