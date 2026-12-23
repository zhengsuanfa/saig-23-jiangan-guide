"""Read models and file services shared by the API and the worker."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

from . import kb as kbmod
from . import speech
from .config import get_settings
from .db import new_id, now_iso
from .errors import ApiError


def building_summary(kb: kbmod.KB, b: dict) -> dict:
    facts = kb.facts_by_building.get(b["id"], [])
    return {"id": b["id"], "seq": b["seq"], "name_zh": b["name_zh"], "search_alias_en": b["search_alias_en"],
            "name_en_short": b["name_en_short"], "directory_no": b["directory_no"], "cluster": b["cluster"],
            "image": b["image"], "image_note": b["image_note"], "fact_count": len(facts),
            "source_count": len({kb.evidence[e]["source_id"] for f in facts for e in f.evidence_ids})}


def fact_view(kb: kbmod.KB, f: kbmod.Fact) -> dict:
    return {"id": f.id, "attribute": f.attribute, "value": f.value, "statement_zh": f.statement_zh, "statement_en": f.statement_en,
            "evidence": [evidence_view(kb, e) for e in f.evidence_ids], "questions": kb.questions.get(f.id, {})}


def evidence_view(kb: kbmod.KB, eid: str) -> dict:
    e = kb.evidence[eid]
    s = kb.sources[e["source_id"]]
    return {"id": e["id"], "source_id": s["id"], "source_title": s["title"], "url": s["url"], "locator": e["locator"], "excerpt": e["excerpt"],
            "verified_at": e["verified_at"], "verify_ok": e["verify_ok"]}


def building_detail(kb: kbmod.KB, bid: str) -> dict:
    b = kb.buildings.get(bid)
    if not b:
        raise ApiError(404, "NOT_FOUND", "建筑不存在 / building not found")
    out = building_summary(kb, b)
    out["facts"] = [fact_view(kb, f) for f in kb.facts_by_building.get(bid, [])]
    out["aliases"] = [{"alias": a[3], "lang": a[2]} for a in kb.aliases if a[1] == bid]
    out["alias_note"] = "英文名称为检索别名，不是官方译名 / English names are search aliases, not official translations."
    return out


_NARR_LOCKS: dict = {}
_NARR_LOCKS_GUARD = threading.Lock()
NARRATION_BUDGET_S = 40.0


def _narr_lock(key) -> threading.Lock:
    with _NARR_LOCKS_GUARD:
        return _NARR_LOCKS.setdefault(key, threading.Lock())


def _model_script(conn: sqlite3.Connection, kb, bid: str, lang: str) -> tuple:
    """(rows [{kind, text, fact_ids}] or None, generation info). The script the language model wrote from this building's
    reviewed facts, cached per building, language, knowledge-base version and model; None when the model is not
    configured, fails or leaves too few sentences that pass the evidence checks (the caller then uses the prewritten
    script and says so)."""
    from . import llm, narration_gen
    st = llm.status()
    if st["state"] not in ("real", "configured_unchecked", "upstream_error"):
        return None, {"source": "prewritten", "reason": f"model {st['state']}"}
    model = st["model"] or ""
    key = (bid, lang, kb.version, model)
    with _narr_lock(key):
        row = conn.execute("SELECT * FROM narration_cache WHERE building_id=? AND lang=? AND kb_version=? AND model=?", key).fetchone()
        if row:
            info = json.loads(row["info_json"])
            info.update(source="model", cached=True)
            return json.loads(row["segments_json"]), info
        t0 = time.monotonic()
        try:
            sents, ginfo, calls = narration_gen.generate(kb, bid, lang, deadline=t0 + NARRATION_BUDGET_S)
        except llm.LLMError as e:
            return None, {"source": "prewritten", "reason": f"model call failed: {e.category}", "model": model}
        base = {"model": model, "provider": st.get("providerName"), "calls": len(calls),
                "latencyMs": int((time.monotonic() - t0) * 1000), "repaired": ginfo.get("repaired"),
                "dropped": ginfo.get("dropped", [])}
        if not sents:
            return None, dict(base, source="prewritten", reason=f"only {ginfo.get('kept', 0)} sentences passed the evidence checks")
        rows = [{"kind": "fact", "text": s["text"], "fact_ids": s["fact_ids"]} for s in sents]
        conn.execute("INSERT OR REPLACE INTO narration_cache (building_id, lang, kb_version, model, provider, created_at, segments_json, info_json) "
                     "VALUES (?,?,?,?,?,?,?,?)", (bid, lang, kb.version, model, st.get("providerId") or "", now_iso(),
                                                  json.dumps(rows, ensure_ascii=False), json.dumps(base, ensure_ascii=False)))
        conn.commit()
        return rows, dict(base, source="model", cached=False)


def narration(conn: sqlite3.Connection, bid: str, lang: str, use_model: bool = True) -> dict:
    kb = kbmod.load(conn)
    if bid not in kb.buildings:
        raise ApiError(404, "NOT_FOUND", "建筑不存在 / building not found")
    pre = [{"kind": r["kind"], "text": r["text"], "fact_ids": [r["fact_id"]] if r["fact_id"] else []}
           for r in conn.execute("SELECT * FROM narration_segment WHERE building_id=? AND lang=? ORDER BY seq", (bid, lang)).fetchall()]
    rows, gen = (_model_script(conn, kb, bid, lang) if use_model else (None, {"source": "prewritten", "reason": "not requested"}))
    if rows:
        # the guide's opening and closing lines carry no historical claim; the middle is the model's checked sentences
        rows = [pre[0]] + rows + [pre[-1]] if pre and pre[0]["kind"] == "guide" and pre[-1]["kind"] == "guide" else rows
    else:
        rows = pre
    citations, marker_of, segs = [], {}, []
    for seq, r in enumerate(rows):
        markers = []
        for fid in r["fact_ids"]:
            f = kb.facts[fid]
            for eid in f.evidence_ids:
                if eid not in marker_of:
                    marker_of[eid] = len(marker_of) + 1
                    ev = evidence_view(kb, eid)
                    src = kb.sources[ev["source_id"]]
                    citations.append({"id": marker_of[eid], "fact_id": f.id, "evidence_id": eid, "source_id": src["id"], "title": src["title"],
                                      "org": src["org"], "platform": src["platform"], "url": src["url"], "published_at": src["published_at"],
                                      "locator": ev["locator"], "excerpt": ev["excerpt"], "verified_at": ev["verified_at"], "verify_ok": ev["verify_ok"]})
                if marker_of[eid] not in markers:
                    markers.append(marker_of[eid])
        segs.append({"seq": seq, "kind": r["kind"], "text": r["text"], "factId": r["fact_ids"][0] if r["fact_ids"] else None,
                     "factIds": r["fact_ids"], "citationIds": markers})
    return {"buildingId": bid, "language": lang, "segments": segs, "citations": citations, "kbVersion": kb.version, "generation": gen}


def _cache_key(engine: str, voice: str, texts) -> str:
    return hashlib.sha256(json.dumps([engine, voice, list(texts)], ensure_ascii=False).encode()).hexdigest()


def _store_audio(conn, kind: str, lang: str, voice: str, key: str, wav: bytes, bounds, filename: str, engine: str = "macos_say") -> dict:
    s = get_settings()
    aid = new_id("aud")
    d = s.files_dir / "audio"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{aid}.wav"
    tmp = path.with_suffix(".part")
    tmp.write_bytes(wav)
    os.replace(tmp, path)
    digest = hashlib.sha256(wav).hexdigest()
    duration = speech.wav_duration_ms(wav)
    segments = [{"index": i, "startMs": a, "endMs": b} for i, (a, b) in enumerate(bounds)]
    conn.execute("INSERT INTO audio(id, kind, lang, engine, voice, cache_key, path, filename, mime, bytes, sha256, duration_ms, segments_json, created_at, expires_at)"
                 " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (aid, kind, lang, engine, voice, key, str(path), filename, "audio/wav", len(wav), digest, duration,
                  json.dumps(segments), now_iso(), now_iso(s.audio_ttl_hours * 3600)))
    return audio_view(conn.execute("SELECT * FROM audio WHERE id=?", (aid,)).fetchone(), cached=False)


def audio_view(row, cached: bool) -> dict:
    return {"audioId": row["id"], "url": f"/api/v1/audio/{row['id']}", "mime": row["mime"], "bytes": row["bytes"], "sha256": row["sha256"],
            "durationMs": row["duration_ms"], "segments": json.loads(row["segments_json"] or "[]"), "engine": row["engine"], "voice": row["voice"],
            "language": row["lang"], "filename": row["filename"], "expiresAt": row["expires_at"], "cached": cached,
            "mode": "real-cloud" if row["engine"] == "doubao" else "real-local"}


def _cached(conn, key: str) -> Optional[dict]:
    row = conn.execute("SELECT * FROM audio WHERE cache_key=? AND expires_at > ? ORDER BY created_at DESC LIMIT 1", (key, now_iso())).fetchone()
    if row and Path(row["path"]).exists():
        return audio_view(row, cached=True)
    return None


def synthesize_texts(conn, kind: str, lang: str, texts, filename: str) -> dict:
    st = speech.tts_status()
    if st["state"] != "ready":
        raise ApiError(503, "SERVICE_UNAVAILABLE", "语音合成未配置或不可用 / TTS not configured", {"tts": st})
    spoken = [speech.speakable(t, lang) for t in texts]
    spoken = [t for t in spoken if t] or ["。"]
    engine = speech.selected_engine()
    hit = _cached(conn, _engine_key(engine, lang, spoken))
    if hit:
        return hit
    out = speech.synthesize_segments(spoken, lang)
    # stored under the key of the engine that actually spoke: a fallback recording never stands in for Doubao later
    res = _store_audio(conn, kind, lang, out["voice"], _engine_key(out["engine"], lang, spoken), out["wav"], out["bounds"], filename,
                       engine=out["engine"])
    for k in ("fallbackFrom", "fallbackReason", "doubao"):
        if k in out:
            res[k] = out[k]
    return res


def _engine_key(engine: str, lang: str, spoken) -> str:
    s = get_settings()
    if engine == "doubao":
        from . import volc_tts
        cfg = volc_tts.load_config()
        return _cache_key(f"doubao:{cfg.model}:{cfg.speed}:{cfg.sample_rate}", cfg.voice(lang), spoken)
    return _cache_key("macos_say", s.tts_voice_zh if lang == "zh" else s.tts_voice_en, spoken)


def synthesize_narration(conn, bid: str, lang: str) -> dict:
    n = narration(conn, bid, lang)
    out = synthesize_texts(conn, "narration", lang, [s["text"] for s in n["segments"]], f"narration-{bid}-{lang}.wav")
    out["segmentSeqs"] = [s["seq"] for s in n["segments"]]
    return out


def cleanup_files(conn) -> dict:
    s = get_settings()
    removed = 0
    for row in conn.execute("SELECT id, path FROM audio WHERE expires_at <= ?", (now_iso(),)).fetchall():
        try:
            Path(row["path"]).unlink()
        except FileNotFoundError:
            pass
        conn.execute("DELETE FROM audio WHERE id=?", (row["id"],))
        removed += 1
    tmp_removed = 0
    tmp = s.files_dir / "tmp"
    if tmp.exists():
        for p in tmp.iterdir():
            if p.is_file() and time.time() - p.stat().st_mtime > 600:
                p.unlink()
                tmp_removed += 1
    from . import volc_tts
    days = float(os.environ.get("VOLC_TTS_CACHE_DAYS", "7"))
    return {"expired_audio_removed": removed, "temp_files_removed": tmp_removed,
            "tts_cache_removed": volc_tts.cleanup_cache(days * 86400)}
