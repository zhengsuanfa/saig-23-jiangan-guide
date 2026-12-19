"""V-xx: Doubao (Volcengine) TTS adapter, run in-process against a FAKE provider (the fake lives only in this test file).
The key and the base URL are replaced by fake values, so even a missing fake could never reach the real service."""
import base64
import io
import json
import math
import struct
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, speech, volc_tts

RATE = 24000


def pcm(ms: int, freq: int = 440) -> bytes:
    n = int(RATE * ms / 1000)
    return b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / RATE))) for i in range(n))


def stream(audio: bytes, final: bool = True) -> str:
    lines = [json.dumps({"event": "ready"})]
    for i in range(0, len(audio), 9600):
        lines.append(json.dumps({"event": "audio", "audio": base64.b64encode(audio[i:i + 9600]).decode()}))
    if final:
        lines.append(json.dumps({"event": "final"}))
    return "\n".join(lines) + "\n"


def error_body(etype: str, code: int = 0) -> str:
    return json.dumps({"event": "error", "error": {"type": etype, "code": code, "message": "fake", "request_id": "up-1"}})


@pytest.fixture()
def fake(server, monkeypatch, tmp_path):
    monkeypatch.setenv("VOLC_IN_TESTS", "1")
    monkeypatch.setenv("VOLC_TTS_API_KEY", "fake-volc-key-000000")
    monkeypatch.setenv("VOLC_TTS_BASE_URL", "https://tts.invalid/api/v3/text-to-speech")
    monkeypatch.setenv("VOLC_TTS_MAX_RETRIES", "2")
    monkeypatch.setenv("VOLC_TTS_BUDGET_S", "20")
    monkeypatch.setenv("TTS_ENGINE", "auto")
    from app import config
    config.get_settings.cache_clear()
    calls = []

    def install(handler):
        def t(url, headers, payload, timeout):
            calls.append({"url": url, "headers": dict(headers), "payload": payload})
            return handler(len(calls), payload)
        volc_tts.set_transport(t)

    volc_tts.LIMITS.calls.clear()
    volc_tts.HEALTH.reset()
    monkeypatch.setattr(volc_tts.time, "sleep", lambda s: None)  # no real waiting between retries
    yield install, calls
    volc_tts.set_transport(None)
    volc_tts.HEALTH.reset()
    config.get_settings.cache_clear()


@pytest.fixture()
def client(server):
    with TestClient(main.app) as c:
        yield c


def ok_handler(ms=600):
    return lambda n, p: (200, stream(pcm(ms)), {"x-tt-logid": f"log-{n}"})


def test_V01_test_env_never_calls_doubao_without_opt_in(server, monkeypatch):
    monkeypatch.delenv("VOLC_IN_TESTS", raising=False)
    monkeypatch.setenv("VOLC_TTS_API_KEY", "fake-volc-key-000000")
    monkeypatch.setenv("TTS_ENGINE", "auto")
    called = []
    volc_tts.set_transport(lambda *a: called.append(a) or (500, "", {}))
    try:
        assert volc_tts.status()["state"] == "disabled" and speech.selected_engine() == "macos_say"
    finally:
        volc_tts.set_transport(None)
    assert not called


def test_V02_request_shape_and_wav_join(fake, client):
    install, calls = fake
    install(ok_handler())
    r = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "巴公房子建于1910年[1]。 V02"})
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["engine"] == "doubao" and a["mode"] == "real-cloud" and a["mime"] == "audio/wav" and "fallbackFrom" not in a
    c = calls[0]
    assert c["url"] == f"https://tts.invalid/api/v3/text-to-speech/{volc_tts.DEFAULT_VOICE_ZH}/streaming"
    assert c["headers"]["X-Api-Key"] == "fake-volc-key-000000" and c["headers"]["X-Request-Id"]
    p = c["payload"]
    assert p["model_id"] == "doubao-seed-tts-3.0" and p["enable_inline_tag"] is False and "voice_settings" not in p
    assert p["output_format"] == {"format": "pcm", "sample_rate": 24000} and "[1]" not in p["text"]
    b = client.get(a["url"])
    assert b.status_code == 200 and b.headers["content-type"] == "audio/wav" and b.headers["X-Content-SHA256"] == a["sha256"]
    import hashlib
    assert hashlib.sha256(b.content).hexdigest() == a["sha256"] and len(b.content) == a["bytes"]
    with wave.open(io.BytesIO(b.content)) as w:
        assert w.getframerate() == RATE and w.getnchannels() == 1 and w.getsampwidth() == 2
    # English uses the English voice
    install(ok_handler())
    client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "en", "text": "Bagong House was built in 1910. V02"})
    assert calls[-1]["url"].endswith(f"/{volc_tts.DEFAULT_VOICE_EN}/streaming")


def test_V03_narration_keeps_sentence_timings(fake, client):
    install, calls = fake
    install(lambda n, p: (200, stream(pcm(400 + 100 * (n % 3))), {}))
    r = client.post("/api/v1/speech/synthesize", json={"kind": "narration", "lang": "zh", "building_id": "xintai"})
    a = r.json()
    segs = a["segments"]
    assert r.status_code == 200 and a["engine"] == "doubao" and len(segs) == len(a["segmentSeqs"]) == len(calls)
    assert all(s["endMs"] > s["startMs"] for s in segs) and all(b["startMs"] >= x["endMs"] for x, b in zip(segs, segs[1:]))
    assert abs(a["durationMs"] - (segs[-1]["endMs"] + 350)) <= 5


def test_V04_cache_by_text_voice_speed(fake, client, monkeypatch):
    install, calls = fake
    install(ok_handler())
    t = "同一句话只合成一次。V04"
    a = volc_tts.synthesize_pcm(t, "zh")
    b = volc_tts.synthesize_pcm(t, "zh")
    assert len(calls) == 1 and a[0] == b[0] and b[1]["cached"] is True
    monkeypatch.setenv("VOLC_TTS_SPEED", "1.2")
    c = volc_tts.synthesize_pcm(t, "zh")
    assert len(calls) == 2 and c[1]["cached"] is False and calls[-1]["payload"]["voice_settings"] == {"speed": 1.2}
    volc_tts.synthesize_pcm(t, "en")
    assert len(calls) == 3                           # another voice is another recording


def test_V05_auth_and_forbidden_are_not_retried_and_fall_back_visibly(fake, client):
    install, calls = fake
    for status, cat in ((401, "auth"), (403, "forbidden")):
        calls.clear()
        install(lambda n, p, s=status: (s, error_body("authentication_error"), {}))
        r = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": f"鉴权失败时回落本机语音 V05 {status}"})
        a = r.json()
        assert r.status_code == 200 and len(calls) == 1
        assert a["engine"] == "macos_say" and a["fallbackFrom"] == "doubao" and a["fallbackReason"]["category"] == cat
        assert volc_tts.status()["state"] == "upstream_error"


def test_V06_rate_limit_and_5xx_are_retried_a_bounded_number_of_times(fake):
    install, calls = fake
    install(lambda n, p: (429, error_body("rate_limit_error"), {"retry-after": "1"}))
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("限流 V06", "zh")
    assert e.value.category == "rate_limited" and len(calls) == 3        # 1 + VOLC_TTS_MAX_RETRIES
    # an error event with rate_limit_error type is a rate limit even when the HTTP status is 400
    calls.clear()
    install(lambda n, p: (400, error_body("rate_limit_error"), {}))
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("限流二 V06", "zh")
    assert e.value.category == "rate_limited" and len(calls) == 3
    calls.clear()
    install(lambda n, p: (502, error_body("server_error"), {}) if n == 1 else (200, stream(pcm(300)), {}))
    audio, meta = volc_tts.synthesize_pcm("先失败后成功 V06", "zh")
    assert audio and meta["attempts"] == 2 and volc_tts.status()["state"] == "real"


def test_V07_bad_request_timeout_network_and_broken_streams(fake):
    install, calls = fake
    install(lambda n, p: (400, error_body("invalid_request_error"), {}))
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("参数错误 V07", "zh")
    assert e.value.category == "bad_request" and len(calls) == 1
    calls.clear()

    def slow(n, p):
        raise httpx.ReadTimeout("slow")
    install(slow)
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("超时 V07", "zh")
    assert e.value.category == "timeout" and len(calls) == 3
    calls.clear()

    def down(n, p):
        raise httpx.ConnectError("refused")
    install(down)
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("断网 V07", "zh")
    assert e.value.category == "network"
    calls.clear()
    install(lambda n, p: (200, stream(pcm(200), final=False), {}))
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("没有 final V07", "zh")
    assert e.value.category == "bad_response"
    # a 200 stream that carries an error event
    install(lambda n, p: (200, json.dumps({"event": "ready"}) + "\n" + error_body("server_error"), {}))
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("流中报错 V07", "zh")
    assert e.value.category == "upstream"
    assert not list((volc_tts.get_settings().files_dir / "tts-cache").glob("*.part"))   # no half-written cache files


def test_V08_local_rate_limit_and_concurrency_cap(fake, monkeypatch):
    install, calls = fake
    install(ok_handler(100))
    monkeypatch.setenv("VOLC_TTS_RATE_LIMIT_PER_MIN", "2")
    volc_tts.synthesize_pcm("一 V08", "zh")
    volc_tts.synthesize_pcm("二 V08", "zh")
    with pytest.raises(volc_tts.TTSError) as e:
        volc_tts.synthesize_pcm("三 V08", "zh")
    assert e.value.category == "rate_limited_local" and len(calls) == 2
    monkeypatch.setenv("VOLC_TTS_RATE_LIMIT_PER_MIN", "100")
    monkeypatch.setenv("VOLC_TTS_MAX_CONCURRENCY", "1")
    monkeypatch.setenv("VOLC_TTS_BUDGET_S", "2")
    sem = volc_tts.LIMITS.semaphore(1)
    sem.acquire()
    try:
        with pytest.raises(volc_tts.TTSError) as e:
            volc_tts.synthesize_pcm("四 V08", "zh")
        assert e.value.category == "busy"
    finally:
        sem.release()


def test_V09_status_ready_and_key_never_leaves_the_adapter(fake, client, conn):
    install, calls = fake
    assert volc_tts.status()["state"] == "configured_unchecked"
    install(ok_handler())
    r = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "状态与脱敏 V09"})
    assert r.status_code == 200
    ready = client.get("/api/v1/ready").json()
    ext = ready["checks"]["external"]["volcengine_tts"]
    assert ext["state"] == "real" and ext["calls_since_start"] >= 1 and ext["env"] == ["VOLC_TTS_API_KEY"]
    assert ready["checks"]["tts"]["engine"] == "doubao" and ready["checks"]["tts"]["fallback"]["engine"] == "macos_say"
    assert ready["checks"]["external"]["volcengine_asr"]["state"] == "configured_unused"
    blob = json.dumps(ready) + r.text + json.dumps([dict(x) for x in conn.execute("SELECT * FROM tts_calls").fetchall()])
    assert "fake-volc-key" not in blob
    row = conn.execute("SELECT * FROM tts_calls ORDER BY created_at DESC LIMIT 1").fetchone()
    assert row["category"] == "ok" and row["text_chars"] > 0 and len(row["text_sha256"]) == 64


def test_V10_engine_choice(fake, monkeypatch, client):
    install, calls = fake
    install(ok_handler())
    monkeypatch.setenv("TTS_ENGINE", "macos_say")
    from app import config
    config.get_settings.cache_clear()
    r = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "强制本机语音 V10"})
    assert r.json()["engine"] == "macos_say" and not calls
    # TTS_ENGINE=doubao but no key here: the local voice speaks and /ready says why
    monkeypatch.setenv("TTS_ENGINE", "doubao")
    monkeypatch.setenv("VOLC_TTS_API_KEY", "")      # empty, not deleted: deleting would let the .env value back in
    config.get_settings.cache_clear()
    st = speech.tts_status()
    assert st["engine"] == "macos_say" and st["doubao"]["state"] == "not_configured"
    # a fallback recording is stored under the local voice's key: the next request tries Doubao again
    monkeypatch.setenv("VOLC_TTS_API_KEY", "fake-volc-key-000000")
    config.get_settings.cache_clear()
    install(lambda n, p: (503, error_body("server_error"), {}))
    first = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "回落后再试豆包 V10"}).json()
    assert first["engine"] == "macos_say" and first["fallbackReason"]["category"] == "upstream"
    install(ok_handler())
    second = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "回落后再试豆包 V10"}).json()
    assert second["engine"] == "doubao" and second["cached"] is False
