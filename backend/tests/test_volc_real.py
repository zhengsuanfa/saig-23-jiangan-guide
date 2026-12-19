"""REAL Doubao TTS checks (VR01-VR02). Paid calls: skipped unless VOLC_REAL=1, which only scripts/test-real.sh sets.
One sentence in Chinese and one in English, each through the real endpoint; each test prints how many HTTP requests it
sent (tts_calls table, fresh database per test) so the report states the exact count. No audio of a person is used."""
import io
import os
import wave

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("VOLC_REAL") != "1", reason="real Doubao TTS checks run only in scripts/test-real.sh")


@pytest.fixture()
def real(monkeypatch, tmp_path):
    monkeypatch.setenv("VOLC_IN_TESTS", "1")
    monkeypatch.setenv("TTS_ENGINE", "doubao")
    monkeypatch.setenv("VAR_DIR", str(tmp_path))        # empty sentence cache: these calls really reach the provider
    from app import config, db, volc_tts
    config.get_settings.cache_clear()
    if volc_tts.load_config().state != "configured":
        pytest.skip("VOLC_TTS_API_KEY not configured in .env")
    conn = db.connect()
    db.migrate(conn)
    conn.commit()
    volc_tts.set_transport(None)
    volc_tts.HEALTH.reset()
    yield conn
    conn.close()
    config.get_settings.cache_clear()


def _requests(conn):
    return conn.execute("SELECT coalesce(sum(attempts), 0) FROM tts_calls").fetchone()[0]


def _check(conn, lang, text):
    from app import speech, volc_tts
    out = speech.synthesize_segments([speech.speakable(text, lang)], lang)
    assert out["engine"] == "doubao" and "fallbackFrom" not in out, out.get("fallbackReason")
    with wave.open(io.BytesIO(out["wav"])) as w:
        secs = w.getnframes() / w.getframerate()
        assert w.getframerate() == volc_tts.load_config().sample_rate and w.getnchannels() == 1
    assert 1.0 < secs < 20.0
    row = conn.execute("SELECT * FROM tts_calls ORDER BY created_at DESC LIMIT 1").fetchone()
    assert row["category"] == "ok" and row["status"] == 200 and row["audio_bytes"] > 10000
    assert volc_tts.status()["state"] == "real"
    print(f"lang={lang} seconds={secs:.1f} voice={out['voice']} requests={_requests(conn)}")


def test_VR01_chinese_sentence(real):
    _check(real, "zh", "汉口景明大楼位于江岸区，是全国重点文物保护单位[1]。")


def test_VR02_english_sentence(real):
    _check(real, "en", "The Jingming Building stands in Jiang'an District, Wuhan.")
