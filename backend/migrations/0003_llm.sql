-- 0003: redacted record of every SAIG gateway call (no key, prompts only as hash + length), and the answer path.
CREATE TABLE llm_calls (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  purpose TEXT NOT NULL,
  model TEXT,
  request_id TEXT NOT NULL,
  upstream_id TEXT,
  status INTEGER,
  category TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  latency_ms INTEGER,
  prompt_sha256 TEXT,
  prompt_chars INTEGER,
  reply_excerpt TEXT,
  usage_json TEXT,
  conversation_id TEXT
);
CREATE INDEX llm_calls_created ON llm_calls(created_at);
CREATE INDEX llm_calls_request ON llm_calls(request_id);
