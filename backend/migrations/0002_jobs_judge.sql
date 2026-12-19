-- 0002: resumable job queue, judge evaluation runs (frozen raw results kept apart from verdicts), imported materials.
CREATE TABLE job (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed','canceled')),
  payload_json TEXT NOT NULL,
  result_json TEXT,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  run_after TEXT NOT NULL,
  cancel_requested INTEGER NOT NULL DEFAULT 0,
  progress INTEGER NOT NULL DEFAULT 0,
  total INTEGER NOT NULL DEFAULT 0,
  idempotency_key TEXT UNIQUE,
  demo_id TEXT REFERENCES demo_session(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  heartbeat_at TEXT
);
CREATE INDEX job_status ON job(status, run_after);
CREATE TABLE eval_run (
  id TEXT PRIMARY KEY,
  demo_id TEXT REFERENCES demo_session(id) ON DELETE CASCADE,
  job_id TEXT,
  suite TEXT NOT NULL,
  case_ids_json TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  frozen_at TEXT,
  env_json TEXT NOT NULL
);
CREATE TABLE eval_item (
  run_id TEXT NOT NULL REFERENCES eval_run(id) ON DELETE CASCADE,
  case_id TEXT NOT NULL,
  seq INTEGER NOT NULL,
  language TEXT NOT NULL,
  question TEXT NOT NULL,
  request_json TEXT,
  response_json TEXT,
  http_status INTEGER,
  latency_ms INTEGER,
  error TEXT,
  started_at TEXT,
  executed_at TEXT,
  PRIMARY KEY (run_id, case_id)
);
CREATE TABLE eval_verdict (
  run_id TEXT NOT NULL REFERENCES eval_run(id) ON DELETE CASCADE,
  case_id TEXT NOT NULL,
  evaluator TEXT NOT NULL CHECK (evaluator IN ('auto','human')),
  verdict TEXT NOT NULL CHECK (verdict IN ('pass','fail','needs_review','blocked','untested')),
  checks_json TEXT NOT NULL,
  note TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY (run_id, case_id, evaluator)
);
CREATE TABLE judge_material (
  id TEXT PRIMARY KEY,
  demo_id TEXT NOT NULL REFERENCES demo_session(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  cases_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
