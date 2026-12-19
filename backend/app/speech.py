"""Speech adapters (server side only).

ASR: faster-whisper (open-source Whisper "small", CTranslate2 int8 on CPU) running locally on this machine.
     Raw uploaded audio is written to a private temp file, decoded, transcribed and deleted in `finally`;
     only the text transcript and the audio's sha256 are stored.
TTS: macOS `say` (system voices Tingting zh_CN / Samantha en_US) -> 16-bit PCM WAV, cached with an expiry.
Cloud providers (Volcengine TTS, SAIG gateway) are only reported as configured / not configured; they are
not called by this build without explicit authorisation.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from pathlib import Path
from typing import List, Optional, Tuple

from .config import get_settings
from .errors import ApiError

BUILDING_VOCAB = ("巴公房子 德明饭店 汉口景明大楼 汉口新泰大楼 汉口赞育药房 汉口电话局旧址 汉口花旗银行大楼 汉口汇丰银行旧址 "
                  "横滨正金银行旧址 汉口上海路天主堂 名录 地址 Bagong House, Deming Hotel, Jingming Building, Xintai Building, "
                  "Zanyu Pharmacy, Hankou Telephone Bureau, Citibank, HSBC, Yokohama Specie Bank, Catholic church.")

_model = None
_model_lock = threading.Lock()
_asr_sem = threading.Semaphore(1)
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="asr")


# ------------------------------------------------------------------ ASR
def asr_status() -> dict:
    s = get_settings()
    if s.asr_engine == "none":
        return {"engine": "none", "state": "not_configured", "detail": "ASR_ENGINE=none"}
    if s.asr_engine != "faster_whisper":
        return {"engine": s.asr_engine, "state": "not_configured", "detail": "unknown ASR_ENGINE"}
    ok = (s.asr_model_dir / "model.bin").exists()
    return {"engine": "faster_whisper", "model": s.asr_model_name, "mode": "real-local",
            "state": ("loaded" if _model is not None else "ready") if ok else "model_missing",
            "detail": None if ok else f"run: backend/.venv/bin/python scripts/download_asr_model.py ({s.asr_model_dir.name})"}


def _get_model():
    global _model
    with _model_lock:
        if _model is None:
            from faster_whisper import WhisperModel
            s = get_settings()
            _model = WhisperModel(str(s.asr_model_dir), device="cpu", compute_type="int8", cpu_threads=4)
        return _model


def sniff_audio(head: bytes) -> Optional[str]:
    if head[:4] == b"\x1aE\xdf\xa3":
        return "audio/webm"
    if head[:4] == b"OggS":
        return "audio/ogg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio/wav"
    if head[4:8] == b"ftyp":
        return "audio/mp4"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    return None


def transcribe(data: bytes, lang_hint: str = "auto", timeout: float = 45.0) -> dict:
    s = get_settings()
    st = asr_status()
    if st["state"] in ("not_configured", "model_missing"):
        raise ApiError(503, "SERVICE_UNAVAILABLE", f"语音识别未就绪 / ASR not ready: {st.get('detail')}", {"asr": st})
    if not data:
        raise ApiError(422, "VALIDATION_ERROR", "音频为空 / empty audio", {"field": "file"})
    if len(data) > s.max_upload_bytes:
        raise ApiError(413, "PAYLOAD_TOO_LARGE", f"音频超过 {s.max_upload_bytes // 1024 // 1024} MB / audio too large")
    mime = sniff_audio(data[:16])
    if not mime:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "不是可识别的音频（支持 webm/ogg/wav/mp4/mp3）/ not a supported audio container")
    digest = hashlib.sha256(data).hexdigest()
    tmp_dir = s.files_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(tmp_dir), prefix="asr-", suffix=".bin")
    t0 = time.perf_counter()
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)

        def run():
            from faster_whisper import decode_audio
            try:
                audio = decode_audio(tmp_name, sampling_rate=16000)
            except Exception as exc:  # undecodable payload
                raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", f"音频无法解码 / audio could not be decoded ({type(exc).__name__})")
            duration_ms = int(len(audio) / 16.0)
            if duration_ms > s.max_audio_seconds * 1000:
                raise ApiError(413, "PAYLOAD_TOO_LARGE", f"录音超过 {s.max_audio_seconds} 秒 / recording too long")
            if duration_ms < 200:
                return "", (lang_hint if lang_hint in ("zh", "en") else "zh"), duration_ms
            model = _get_model()
            language = lang_hint if lang_hint in ("zh", "en") else None
            prompt = "以下是普通话的句子，使用简体中文。" + BUILDING_VOCAB if language != "en" else BUILDING_VOCAB
            with _asr_sem:
                segs, info = model.transcribe(audio, language=language, beam_size=1, vad_filter=True, initial_prompt=prompt,
                                              condition_on_previous_text=False)
                text = "".join(x.text for x in segs).strip()
                lang = info.language
                if lang not in ("zh", "en"):
                    probs = dict(info.all_language_probs or [])
                    lang = "zh" if probs.get("zh", 0) >= probs.get("en", 0) else "en"
                    segs, info = model.transcribe(audio, language=lang, beam_size=1, vad_filter=True, initial_prompt=prompt)
                    text = "".join(x.text for x in segs).strip()
            return text, lang, duration_ms

        fut = _pool.submit(run)
        try:
            text, lang, duration_ms = fut.result(timeout=timeout)
        except FutTimeout:
            raise ApiError(504, "UPSTREAM_TIMEOUT", "语音识别超时 / ASR timed out")
    finally:
        try:
            os.unlink(tmp_name)          # raw audio is never kept
        except FileNotFoundError:
            pass
    return {"text": text, "language": lang, "durationMs": duration_ms, "engine": "faster_whisper", "model": s.asr_model_name,
            "audioSha256": digest, "mime": mime, "latencyMs": int((time.perf_counter() - t0) * 1000)}


# ------------------------------------------------------------------ TTS
_voices_cache: Optional[List[str]] = None


def _voices() -> List[str]:
    global _voices_cache
    if _voices_cache is None:
        try:
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
            _voices_cache = [line.split("  ")[0].strip() for line in out.splitlines() if line.strip()]
        except Exception:
            _voices_cache = []
    return _voices_cache


def tts_status() -> dict:
    s = get_settings()
    if s.tts_engine == "none":
        return {"engine": "none", "state": "not_configured"}
    if s.tts_engine != "macos_say":
        return {"engine": s.tts_engine, "state": "not_configured", "detail": "unknown TTS_ENGINE"}
    if not shutil.which("say"):
        return {"engine": "macos_say", "state": "unavailable", "detail": "`say` not found (macOS only)"}
    v = _voices()
    zh_ok = any(x.startswith(s.tts_voice_zh) for x in v)
    en_ok = any(x.startswith(s.tts_voice_en) for x in v)
    return {"engine": "macos_say", "mode": "real-local", "state": "ready" if zh_ok and en_ok else "voice_missing",
            "voices": {"zh": s.tts_voice_zh if zh_ok else None, "en": s.tts_voice_en if en_ok else None}}


_CJK_RUN = re.compile(r"[\u3400-\u9fff（）“”‘’《》、，。：；·]+")


def speakable(text: str, lang: str) -> str:
    t = re.sub(r"\[\d+\]", "", text)
    if lang == "en":
        t = re.sub(r"\(([^)]*[\u3400-\u9fff][^)]*)\)", "", t)   # drop Chinese glosses in parentheses
        t = _CJK_RUN.sub(" ", t)
        t = re.sub(r"“\s*”|\"\s*\"", "", t)
        t = re.sub(r"\s+([,.;:])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def _say_wav(text: str, voice: str, rate: int, timeout: float = 40.0) -> bytes:
    s = get_settings()
    tmp_dir = s.files_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(tmp_dir)) as d:
        src = Path(d) / "in.txt"
        dst = Path(d) / "out.wav"
        src.write_text(text, encoding="utf-8")
        try:
            subprocess.run(["say", "-v", voice, "-r", str(rate), "-f", str(src), "-o", str(dst), "--file-format=WAVE", "--data-format=LEI16@22050"],
                           check=True, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ApiError(504, "UPSTREAM_TIMEOUT", "语音合成超时 / TTS timed out")
        except subprocess.CalledProcessError as exc:
            raise ApiError(502, "UPSTREAM_FAILED", f"语音合成失败 / TTS failed: {exc.stderr.decode(errors='ignore')[:200]}")
        return dst.read_bytes()


def synthesize_segments(texts: List[str], lang: str) -> Tuple[bytes, List[Tuple[int, int]], str]:
    """Synthesize each segment with the system voice and concatenate into one WAV; returns (wav, [(start_ms,end_ms)], voice)."""
    st = tts_status()
    if st["state"] != "ready":
        raise ApiError(503, "SERVICE_UNAVAILABLE", "语音合成未就绪 / TTS not ready", {"tts": st})
    s = get_settings()
    voice = s.tts_voice_zh if lang == "zh" else s.tts_voice_en
    rate = 200 if lang == "zh" else 175
    frames, params, bounds, cursor = [], None, [], 0
    gap = None
    for t in texts:
        wav = _say_wav(t, voice, rate)
        with wave.open(io.BytesIO(wav)) as w:
            if params is None:
                params = w.getparams()
                gap = b"\x00\x00" * int(params.framerate * 0.35) * params.nchannels
            data = w.readframes(w.getnframes())
            n = w.getnframes()
        start = cursor
        cursor += int(n * 1000 / params.framerate)
        bounds.append((start, cursor))
        frames.append(data)
        frames.append(gap)
        cursor += 350
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(params.nchannels)
        w.setsampwidth(params.sampwidth)
        w.setframerate(params.framerate)
        w.writeframes(b"".join(frames))
    return out.getvalue(), bounds, voice


def wav_duration_ms(data: bytes) -> int:
    with wave.open(io.BytesIO(data)) as w:
        return int(w.getnframes() * 1000 / w.getframerate())
