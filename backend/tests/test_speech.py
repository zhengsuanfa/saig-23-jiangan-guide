"""S-xx: real speech round trips (no stubs): macOS `say` produces spoken audio, the API transcribes it with the
local faster-whisper model, and TTS output is read back as bytes. Raw audio must not be kept."""
import hashlib

import pytest

from tests.conftest import say_wav
from tests.test_api import assert_error


@pytest.mark.parametrize("text,voice,lang,expect", [
    ("巴公房子是哪一年建成的", "Tingting", "zh", ["巴公房子", "建成"]),
    ("How many floors does Bagong House have", "Samantha", "en", ["floors", "bagong"]),
])
def test_S01_real_asr_then_question(http, var_dir, text, voice, lang, expect):
    wav = say_wav(text, voice, var_dir / f"asr-{lang}.wav")
    r = http.post("/api/v1/speech/transcribe", files={"file": (f"rec-{lang}.wav", wav, "audio/wav")}, data={"lang": "auto"})
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["engine"] == "faster_whisper" and t["language"] == lang and not t["empty"]
    low = t["text"].lower().replace(" ", "")
    for e in expect:
        assert e.lower().replace(" ", "") in low, t["text"]
    assert t["audioPersisted"] is False and t["audioSha256"] == hashlib.sha256(wav).hexdigest()
    # the edited/confirmed transcript goes to Q&A with input_mode=voice
    a = http.post("/api/v1/questions", json={"question": t["text"], "input_mode": "voice", "transcript_id": t["transcriptId"],
                                            "building_id": "bagong"}).json()
    assert a["status"] == "direct" and a["inputMode"] == "voice"
    # no raw audio left on disk
    leftovers = [p for p in (var_dir / "files").rglob("*") if p.is_file() and "upload" in p.name]
    assert leftovers == []


def test_S02_tts_answer_audio_zh_and_en(http):
    for q, lang in (("巴公房子有几层？", "zh"), ("How many floors does Bagong House have?", "en")):
        a = http.post("/api/v1/questions", json={"question": q}).json()
        m = http.post("/api/v1/speech/synthesize", json={"kind": "answer", "turn_id": a["turnId"], "lang": lang},
                      headers={"X-Conversation-Token": a["conversationToken"]})
        assert m.status_code == 200, m.text
        meta = m.json()
        body = http.get(meta["url"]).content
        assert body[:4] == b"RIFF" and hashlib.sha256(body).hexdigest() == meta["sha256"]
        assert meta["voice"] in ("Tingting", "Samantha") and meta["durationMs"] > 800


def test_S03_narration_audio_has_segment_timings(http):
    m = http.post("/api/v1/speech/synthesize", json={"kind": "narration", "building_id": "catholic", "lang": "en"}).json()
    segs = m["segments"]
    assert len(segs) >= 4 and all(s["endMs"] > s["startMs"] for s in segs)
    assert segs[-1]["endMs"] <= m["durationMs"] + 50
    meta = http.get(f"/api/v1/audio/{m['audioId']}/meta").json()
    assert meta["sha256"] == m["sha256"]


def test_S04_too_long_recording_rejected(http, var_dir):
    long = var_dir / "long.wav"
    # 70 s of silence at 8 kHz mono 16-bit = ~1.1 MB, a valid WAV longer than the 60 s limit
    import struct
    n = 8000 * 70
    data = b"\x00\x00" * n
    hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16) + b"data" + struct.pack("<I", len(data))
    long.write_bytes(hdr + data)
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("long.wav", long.read_bytes(), "audio/wav")}), 413, "PAYLOAD_TOO_LARGE")
