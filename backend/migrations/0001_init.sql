-- 0001: knowledge base (Building, Alias, Source, Evidence, Fact), conversations (Conversation, Turn, Citation), Audio.
CREATE TABLE building (
  id TEXT PRIMARY KEY,
  seq INTEGER NOT NULL UNIQUE,
  name_zh TEXT NOT NULL,
  search_alias_en TEXT NOT NULL,          -- English *search alias*, not an official translation
  name_en_short TEXT NOT NULL,
  directory_no TEXT,
  cluster TEXT,
  image TEXT,
  image_note TEXT NOT NULL
);
CREATE TABLE alias (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  building_id TEXT NOT NULL REFERENCES building(id) ON DELETE CASCADE,
  alias TEXT NOT NULL,
  norm TEXT NOT NULL,
  lang TEXT NOT NULL CHECK (lang IN ('zh','en')),
  UNIQUE (building_id, norm)
);
CREATE TABLE source (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  title_en TEXT,
  org TEXT NOT NULL,
  platform TEXT NOT NULL,
  url TEXT NOT NULL,
  published_at TEXT,
  published_note TEXT,
  kind TEXT NOT NULL,
  reuse_note TEXT,
  verified_at TEXT,                       -- last online verbatim check (UTC ISO)
  page_sha256 TEXT,                       -- page version at verification time
  verify_ok INTEGER
);
CREATE TABLE evidence (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES source(id),
  locator TEXT NOT NULL,                  -- paragraph / table row
  excerpt TEXT NOT NULL,                  -- short verbatim excerpt only
  match_kind TEXT NOT NULL,
  excerpt_sha256 TEXT NOT NULL,
  verified_at TEXT,
  verify_ok INTEGER
);
CREATE TABLE fact (
  id TEXT PRIMARY KEY,
  building_id TEXT NOT NULL REFERENCES building(id),
  attribute TEXT NOT NULL,
  value TEXT NOT NULL,
  statement_zh TEXT NOT NULL,
  statement_en TEXT NOT NULL,             -- same fact id for the translation
  answer_type TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  kb_version TEXT NOT NULL
);
CREATE INDEX fact_building_attr ON fact(building_id, attribute);
CREATE TABLE fact_evidence (
  fact_id TEXT NOT NULL REFERENCES fact(id) ON DELETE CASCADE,
  evidence_id TEXT NOT NULL REFERENCES evidence(id),
  PRIMARY KEY (fact_id, evidence_id)
);
CREATE TABLE fact_question (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  fact_id TEXT NOT NULL REFERENCES fact(id) ON DELETE CASCADE,
  lang TEXT NOT NULL,
  text TEXT NOT NULL
);
CREATE TABLE narration_segment (
  building_id TEXT NOT NULL REFERENCES building(id),
  lang TEXT NOT NULL,
  seq INTEGER NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('guide','fact')),
  text TEXT NOT NULL,
  fact_id TEXT REFERENCES fact(id),
  PRIMARY KEY (building_id, lang, seq)
);
CREATE TABLE other_site (
  name TEXT PRIMARY KEY,
  match_json TEXT NOT NULL
);
CREATE TABLE kb_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE demo_session (
  id TEXT PRIMARY KEY,
  token_sha256 TEXT NOT NULL,
  label TEXT,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE TABLE conversation (
  id TEXT PRIMARY KEY,
  owner_sha256 TEXT NOT NULL,
  demo_id TEXT REFERENCES demo_session(id) ON DELETE CASCADE,
  building_id TEXT REFERENCES building(id),
  last_attribute TEXT,
  lang TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE turn (
  id TEXT PRIMARY KEY,
  conversation_id TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  question TEXT NOT NULL,
  question_lang TEXT NOT NULL,
  input_mode TEXT NOT NULL CHECK (input_mode IN ('text','voice')),
  transcript_id TEXT,
  building_id TEXT,
  status TEXT NOT NULL CHECK (status IN ('direct','clarify','unknown','unavailable')),
  answer TEXT NOT NULL,
  answer_lang TEXT NOT NULL,
  response_json TEXT NOT NULL,
  retrieval_json TEXT NOT NULL,
  latency_ms INTEGER NOT NULL,
  idempotency_key TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (conversation_id, seq),
  UNIQUE (conversation_id, idempotency_key)
);
CREATE TABLE citation (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  turn_id TEXT NOT NULL REFERENCES turn(id) ON DELETE CASCADE,
  marker INTEGER NOT NULL,
  fact_id TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  source_id TEXT NOT NULL
);
CREATE TABLE audio (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('narration','answer','text')),
  lang TEXT NOT NULL,
  engine TEXT NOT NULL,
  voice TEXT NOT NULL,
  cache_key TEXT NOT NULL,
  path TEXT NOT NULL,
  filename TEXT NOT NULL,
  mime TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  duration_ms INTEGER NOT NULL,
  segments_json TEXT,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE INDEX audio_cache ON audio(cache_key);
CREATE TABLE transcript (
  id TEXT PRIMARY KEY,
  lang TEXT NOT NULL,
  text TEXT NOT NULL,
  duration_ms INTEGER NOT NULL,
  engine TEXT NOT NULL,
  model TEXT NOT NULL,
  audio_sha256 TEXT NOT NULL,
  audio_persisted INTEGER NOT NULL DEFAULT 0,  -- raw audio is never kept by default
  latency_ms INTEGER NOT NULL,
  demo_id TEXT REFERENCES demo_session(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL
);
