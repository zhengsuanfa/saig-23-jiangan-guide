"""One-off probe of the Doubao (Volcengine) speech APIs with the single console API key (VOLC_TTS_API_KEY).
Makes exactly the calls named on the command line, prints and saves only redacted facts (never the key, never headers):
  tts-pcm : 1 TTS call asking for raw PCM (does the endpoint return PCM? -> frames can be joined exactly like `say`)
  asr     : 1 call to the flash file-recognition API with a short local recording (macOS `say`, never a person's voice)
Usage: backend/.venv/bin/python scripts/volc_probe.py tts-pcm asr  -> evidence/volc/probe.json"""
import base64
import json
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import os  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings()  # loads the gitignored .env into the environment
KEY = os.environ.get("VOLC_TTS_API_KEY", "").strip()
OUT = ROOT / "evidence" / "volc" / "probe.json"


def tts_pcm() -> dict:
    voice = os.environ.get("VOLC_TTS_VOICE", "multi_female_kefunvsheng_v3_uranus_bigtts")
    base = os.environ.get("VOLC_TTS_BASE_URL", "https://voice.cn-beijing.volces.com/api/v3/text-to-speech").rstrip("/")
    rid = uuid.uuid4().hex
    body = {"text": "巴公房子建于1910年。", "model_id": os.environ.get("VOLC_TTS_MODEL", "doubao-seed-tts-3.0"),
            "output_format": {"format": "pcm", "sample_rate": 24000}, "enable_inline_tag": False}
    t0 = time.perf_counter()
    with httpx.Client(timeout=30) as c:
        r = c.post(f"{base}/{voice}/streaming", headers={"X-Api-Key": KEY, "Content-Type": "application/json", "X-Request-Id": rid}, json=body)
    events, audio = [], b""
    for line in r.text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            events.append("non-json")
            continue
        events.append(ev.get("event"))
        if ev.get("event") == "audio":
            audio += base64.b64decode(ev.get("audio") or "")
        if ev.get("event") == "error":
            e = ev.get("error") or {}
            events[-1] = f"error:{e.get('type')}:{e.get('code')}:{(e.get('message') or '')[:120]}"
    return {"call": "tts", "requested_format": "pcm", "voice": voice, "http": r.status_code, "requestId": rid,
            "latencyMs": int((time.perf_counter() - t0) * 1000), "events": sorted(set(events)), "audioBytes": len(audio),
            "head_hex": audio[:4].hex(), "looks_like": "RIFF/WAV" if audio[:4] == b"RIFF" else "ID3/MP3" if audio[:3] == b"ID3" or audio[:2] == b"\xff\xfb" else "raw (headerless)"}


def asr() -> dict:
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "q.wav"
        subprocess.run(["say", "-v", "Tingting", "-o", str(wav), "--file-format=WAVE", "--data-format=LEI16@16000", "巴公房子是哪一年建成的？"], check=True)
        data = wav.read_bytes()
    rid = str(uuid.uuid4())
    body = {"user": {"uid": "jiangan-guide-probe"}, "audio": {"data": base64.b64encode(data).decode()}, "request": {"model_name": "bigmodel"}}
    headers = {"X-Api-Key": KEY, "X-Api-Resource-Id": "volc.bigasr.auc_turbo", "X-Api-Request-Id": rid, "X-Api-Sequence": "-1"}
    t0 = time.perf_counter()
    with httpx.Client(timeout=30) as c:
        r = c.post("https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash", headers=headers, json=body)
    try:
        j = r.json()
    except ValueError:
        j = {}
    return {"call": "asr", "endpoint": "POST https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash",
            "resourceId": "volc.bigasr.auc_turbo", "input": "macOS say Tingting, 16 kHz WAV, '巴公房子是哪一年建成的？'",
            "inputBytes": len(data), "http": r.status_code, "requestId": rid,
            "apiStatus": r.headers.get("X-Api-Status-Code"), "apiMessage": (r.headers.get("X-Api-Message") or "")[:160],
            "latencyMs": int((time.perf_counter() - t0) * 1000), "text": ((j.get("result") or {}).get("text") or "")[:200],
            "error": None if r.status_code == 200 else (r.text or "")[:200]}


def main():
    if not KEY:
        print("VOLC_TTS_API_KEY not configured")
        sys.exit(2)
    results = []
    for what in sys.argv[1:]:
        results.append({"tts-pcm": tts_pcm, "asr": asr}[what]())
        print(json.dumps(results[-1], ensure_ascii=False))
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"runs": []}
    prev["runs"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "paidCalls": len(results), "results": results})
    OUT.write_text(json.dumps(prev, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
