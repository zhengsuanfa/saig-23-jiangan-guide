"""Knowledge base: seed from backend/data/knowledge.json into SQLite, and an in-memory read model
(rebuilt from the database, never from the JSON) used by retrieval."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .config import BACKEND
from .db import now_iso, tx
from .textnorm import norm

KNOWLEDGE = BACKEND / "data" / "knowledge.json"
VERIFICATION = BACKEND / "data" / "source-verification.json"


def seed(conn: sqlite3.Connection) -> dict:
    kb = json.loads(KNOWLEDGE.read_text(encoding="utf-8"))
    ver = json.loads(VERIFICATION.read_text(encoding="utf-8")) if VERIFICATION.exists() else {"sources": [], "evidence": []}
    vsrc = {s["id"]: s for s in ver.get("sources", [])}
    vev = {e["id"]: e for e in ver.get("evidence", []) if e.get("excerpt_sha256")}
    checked_at = ver.get("checked_at")
    with tx(conn):
        for t in ("narration_segment", "fact_question", "fact_evidence", "fact", "evidence", "source", "alias", "other_site"):
            conn.execute(f"DELETE FROM {t}")
        conn.execute("DELETE FROM kb_meta WHERE key IN ('kb_version','seeded_at','verification_checked_at')")
        for b in kb["buildings"]:
            conn.execute(
                "INSERT INTO building(id, seq, name_zh, search_alias_en, name_en_short, directory_no, cluster, image, image_note) "
                "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET seq=excluded.seq, name_zh=excluded.name_zh, "
                "search_alias_en=excluded.search_alias_en, name_en_short=excluded.name_en_short, directory_no=excluded.directory_no, "
                "cluster=excluded.cluster, image=excluded.image, image_note=excluded.image_note",
                (b["id"], b["seq"], b["name_zh"], b["search_alias_en"], b["name_en_short"], b["directory_no"], b["cluster"], b["image"], b["image_note"]),
            )
            for a in b["aliases"]:
                conn.execute("INSERT OR IGNORE INTO alias(building_id, alias, norm, lang) VALUES (?,?,?,?)",
                             (b["id"], a["alias"], norm(a["alias"]), a["lang"]))
        for s in kb["sources"]:
            v = vsrc.get(s["id"], {})
            conn.execute(
                "INSERT INTO source(id,title,title_en,org,platform,url,published_at,published_note,kind,reuse_note,verified_at,page_sha256,verify_ok) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (s["id"], s["title"], s.get("title_en"), s["org"], s["platform"], s["url"], s.get("published_at"), s.get("published_note"),
                 s["kind"], s.get("reuse_note"), checked_at if v else None, v.get("page_sha256"), (1 if v.get("ok") else 0) if v else None),
            )
        for e in kb["evidence"]:
            v = vev.get(e["id"])
            ok = None
            if v is not None:
                ok = 1 if (v["ok"] and v["excerpt_sha256"] == e["excerpt_sha256"]) else 0
            conn.execute(
                "INSERT INTO evidence(id, source_id, locator, excerpt, match_kind, excerpt_sha256, verified_at, verify_ok) VALUES (?,?,?,?,?,?,?,?)",
                (e["id"], e["source_id"], e["locator"], e["excerpt"], e["match"], e["excerpt_sha256"], checked_at if v else None, ok),
            )
        for f in kb["facts"]:
            conn.execute(
                "INSERT INTO fact(id, building_id, attribute, value, statement_zh, statement_en, answer_type, note, status, kb_version) "
                "VALUES (?,?,?,?,?,?,?,?, 'active', ?)",
                (f["id"], f["building_id"], f["attribute"], f["value"], f["statement_zh"], f["statement_en"], f["answer_type"], f.get("note"), kb["kb_version"]),
            )
            for eid in f["evidence_ids"]:
                conn.execute("INSERT INTO fact_evidence(fact_id, evidence_id) VALUES (?,?)", (f["id"], eid))
            for lang, qs in (f.get("questions") or {}).items():
                for q in qs:
                    conn.execute("INSERT INTO fact_question(fact_id, lang, text) VALUES (?,?,?)", (f["id"], lang, q))
        for n in kb["narrations"]:
            for i, seg in enumerate(n["segments"]):
                conn.execute("INSERT INTO narration_segment(building_id, lang, seq, kind, text, fact_id) VALUES (?,?,?,?,?,?)",
                             (n["building_id"], n["lang"], i, seg["kind"], seg["text"], seg.get("fact_id")))
        for o in kb["other_listed_sites"]:
            conn.execute("INSERT INTO other_site(name, match_json) VALUES (?,?)", (o["name"], json.dumps(o["match"], ensure_ascii=False)))
        conn.execute("INSERT INTO kb_meta(key, value) VALUES ('kb_version', ?), ('seeded_at', ?), ('verification_checked_at', ?)",
                     (kb["kb_version"], now_iso(), checked_at or ""))
    return {"kb_version": kb["kb_version"], "facts": len(kb["facts"]), "sources": len(kb["sources"])}


@dataclass
class Fact:
    id: str
    building_id: str
    attribute: str
    value: str
    statement_zh: str
    statement_en: str
    answer_type: str
    evidence_ids: List[str] = field(default_factory=list)


@dataclass
class KB:
    version: str
    buildings: Dict[str, dict]
    aliases: List[tuple]                       # (norm, building_id, lang, alias)
    facts: Dict[str, Fact]
    facts_by_building: Dict[str, List[Fact]]
    evidence: Dict[str, dict]
    sources: Dict[str, dict]
    other_sites: List[tuple]                   # (norm, name)
    questions: Dict[str, Dict[str, List[str]]]  # fact_id -> lang -> sample questions


_cache: Optional[KB] = None
_lock = threading.Lock()


def load(conn: sqlite3.Connection, force: bool = False) -> KB:
    global _cache
    row = conn.execute("SELECT value FROM kb_meta WHERE key='kb_version'").fetchone()
    version = row[0] if row else ""
    with _lock:
        if _cache is not None and _cache.version == version and not force:
            return _cache
        buildings = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM building ORDER BY seq")}
        aliases = [(r["norm"], r["building_id"], r["lang"], r["alias"]) for r in conn.execute("SELECT * FROM alias")]
        evidence = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM evidence")}
        sources = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM source")}
        facts: Dict[str, Fact] = {}
        for r in conn.execute("SELECT * FROM fact WHERE status='active' ORDER BY rowid"):
            facts[r["id"]] = Fact(r["id"], r["building_id"], r["attribute"], r["value"], r["statement_zh"], r["statement_en"], r["answer_type"])
        for r in conn.execute("SELECT fact_id, evidence_id FROM fact_evidence ORDER BY rowid"):
            if r[0] in facts:
                facts[r[0]].evidence_ids.append(r[1])
        by_b: Dict[str, List[Fact]] = {}
        for f in facts.values():
            by_b.setdefault(f.building_id, []).append(f)
        others = []
        for r in conn.execute("SELECT name, match_json FROM other_site"):
            for m in json.loads(r[1]):
                others.append((norm(m), r[0]))
        qs: Dict[str, Dict[str, List[str]]] = {}
        for r in conn.execute("SELECT fact_id, lang, text FROM fact_question ORDER BY id"):
            qs.setdefault(r[0], {}).setdefault(r[1], []).append(r[2])
        _cache = KB(version, buildings, aliases, facts, by_b, evidence, sources, others, qs)
        return _cache
