"""F-xx: upstream / internal failure handling, run in-process with fault injection (stubs live only in tests).
A failure must surface as an error with a code and requestId, never as a "no reliable information" answer."""
import pytest
from fastapi.testclient import TestClient

from app import main, qa, speech
from app.errors import ApiError


@pytest.fixture()
def client(server):
    with TestClient(main.app) as c:
        yield c


def test_F01_qa_crash_is_unavailable_not_unknown(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("index corrupted")
    monkeypatch.setattr(qa, "ask", boom)
    r = client.post("/api/v1/questions", json={"question": "巴公房子是哪年建成的？"})
    assert r.status_code == 503
    e = r.json()["error"]
    assert e["code"] == "SERVICE_UNAVAILABLE" and e["details"]["status"] == "unavailable" and e["requestId"]
    assert "暂无确切资料" not in r.text.replace("不是“暂无确切资料”", "")


def test_F02_asr_timeout_maps_to_504(client, monkeypatch):
    def slow(*a, **k):
        raise ApiError(504, "UPSTREAM_TIMEOUT", "语音识别超时 / ASR timed out")
    monkeypatch.setattr(speech, "transcribe", slow)
    r = client.post("/api/v1/speech/transcribe", files={"file": ("a.wav", b"RIFF....WAVE", "audio/wav")})
    assert r.status_code == 504 and r.json()["error"]["code"] == "UPSTREAM_TIMEOUT"


def test_F03_asr_not_configured_is_explicit(client, monkeypatch):
    monkeypatch.setattr(speech, "asr_status", lambda: {"state": "not_configured", "engine": "none", "mode": "not_configured", "detail": "ASR_ENGINE=none"})
    r = client.post("/api/v1/speech/transcribe", files={"file": ("a.wav", b"RIFF....WAVEfmt ", "audio/wav")})
    assert r.status_code == 503 and r.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_F04_tts_failure_is_upstream_error(client, monkeypatch):
    def broken(*a, **k):
        raise ApiError(502, "UPSTREAM_FAILED", "语音合成失败 / TTS failed")
    monkeypatch.setattr(speech, "synthesize_segments", broken)
    r = client.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "测试一句新的话 F04"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "UPSTREAM_FAILED"


def test_F05_restart_keeps_conversations_and_audio(server, http):
    """Data written through the live server is readable by a fresh app instance (simulated restart)."""
    a = http.post("/api/v1/questions", json={"question": "汉口景明大楼在哪里？"}).json()
    m = http.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "zh", "text": "重启后仍可读取的音频。"}).json()
    with TestClient(main.app) as fresh:
        v = fresh.get(f"/api/v1/conversations/{a['conversationId']}", headers={"X-Conversation-Token": a["conversationToken"]})
        assert v.status_code == 200 and v.json()["turns"][0]["question"] == "汉口景明大楼在哪里？"
        b = fresh.get(m["url"])
        assert b.status_code == 200 and b.headers["X-Content-SHA256"] == m["sha256"]
