-- 0005: narration scripts written by the language model from a building's reviewed facts, one per building, language,
-- knowledge-base version and model. Each sentence was checked against its cited facts before it was stored; a new
-- knowledge-base version or another model means a new script.
CREATE TABLE narration_cache (
  building_id TEXT NOT NULL,
  lang TEXT NOT NULL,
  kb_version TEXT NOT NULL,
  model TEXT NOT NULL,
  provider TEXT NOT NULL,
  created_at TEXT NOT NULL,
  segments_json TEXT NOT NULL,
  info_json TEXT NOT NULL,
  PRIMARY KEY (building_id, lang, kb_version, model)
);
