-- 0004: redacted record of every Doubao (Volcengine) TTS request: no key, the text only as hash + length.
CREATE TABLE tts_calls (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT,
  voice TEXT,
  request_id TEXT NOT NULL,
  upstream_id TEXT,
  status INTEGER,
  category TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  latency_ms INTEGER,
  text_sha256 TEXT,
  text_chars INTEGER,
  audio_bytes INTEGER,
  cached INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX tts_calls_created ON tts_calls(created_at);
