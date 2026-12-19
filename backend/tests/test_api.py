"""A-xx: API contract + integration over real HTTP against the test server and its SQLite database."""
import concurrent.futures as cf
import hashlib
import json
import uuid

import pytest

from app import kb as kbmod

BUILDINGS = ["bagong", "deming", "jingming", "xintai", "zanyu", "telephone", "citibank", "hsbc", "yokohama", "catholic"]
REQUIRED_PATHS = ["/api/v1/health", "/api/v1/ready", "/api/v1/buildings", "/api/v1/buildings/{building_id}", "/api/v1/narrations",
                  "/api/v1/questions", "/api/v1/sources/{source_id}", "/api/v1/speech/transcribe", "/api/v1/speech/synthesize",
                  "/api/v1/conversations/{conversation_id}", "/api/v1/jobs/{job_id}"]


def assert_error(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()["error"]
    assert body["code"] == code
    assert body["requestId"] and r.headers.get("X-Request-Id") == body["requestId"]
    return body


def test_A01_health_ready(http):
    assert http.get("/api/v1/health").json()["status"] == "ok"
    r = http.get("/api/v1/ready").json()
    assert r["env"] == "test"
    c = r["checks"]
    assert c["database"]["state"] == "ok" and c["knowledge"]["buildings"] == 10
    assert c["knowledge"]["evidence_verified_online"] == c["knowledge"]["evidence"]
    assert c["asr"]["mode"] == "real-local" and c["tts"]["mode"] == "real-local"
    # paid providers are reported as not configured, never as working
    # paid providers: not configured, or configured but disabled in the test environment; never "real" here
    # (whether the variables exist depends on the machine; a configured-but-unused provider says so, and is never "real")
    assert all(v["state"] in ("not_configured", "disabled", "configured_unused") for v in c["external"].values())


def test_A02_openapi_contract_has_minimum_api(http):
    spec = http.get("/api/v1/openapi.json").json()
    for p in REQUIRED_PATHS:
        assert p in spec["paths"], p
    ans = spec["components"]["schemas"]["AnswerOut"]["properties"]
    for k in ("answer", "language", "status", "claims", "citationIds", "sources"):
        assert k in ans
    assert "ErrorResponse" in spec["components"]["schemas"]


def test_A03_buildings_list_and_detail(http):
    items = http.get("/api/v1/buildings").json()["items"]
    assert [b["id"] for b in items] == BUILDINGS
    for b in items:
        assert b["fact_count"] >= 3, b["id"]
        assert "AI" in b["image_note"]
    d = http.get("/api/v1/buildings/hsbc").json()
    assert d["facts"] and all(f["evidence"] for f in d["facts"])
    assert_error(http.get("/api/v1/buildings/nope"), 404, "NOT_FOUND")


def test_A04_building_search_aliases(http):
    assert [b["id"] for b in http.get("/api/v1/buildings", params={"q": "Yokohama"}).json()["items"]] == ["yokohama"]
    assert [b["id"] for b in http.get("/api/v1/buildings", params={"q": "天主堂"}).json()["items"]] == ["catholic"]
    r = http.get("/api/v1/buildings", params={"q": "新泰茶厂水塔"}).json()
    assert r["items"] == [] and r["outOfScope"]


@pytest.mark.parametrize("bid", BUILDINGS)
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_A05_narration_every_building_cited(http, bid, lang):
    n = http.get("/api/v1/narrations", params={"building_id": bid, "lang": lang}).json()
    facts = [s for s in n["segments"] if s["kind"] == "fact"]
    assert len(facts) >= 3
    assert all(s["citationIds"] for s in facts)
    ids = {c["id"] for c in n["citations"]}
    assert all(set(s["citationIds"]) <= ids for s in facts)


@pytest.mark.parametrize("bid", BUILDINGS)
def test_A06_every_building_answers_three_sourced_questions_both_languages(http, conn, bid):
    kb = kbmod.load(conn, force=True)
    qs = conn.execute("SELECT q.text, q.lang FROM fact_question q JOIN fact f ON f.id=q.fact_id WHERE f.building_id=?", (bid,)).fetchall()
    zh = [q[0] for q in qs if q[1] == "zh"][:3]
    en = [q[0] for q in qs if q[1] == "en"][:3]
    assert len(zh) >= 3 and len(en) >= 3, bid
    for q in zh + en:
        a = http.post("/api/v1/questions", json={"question": q, "building_id": bid}).json()
        assert a["status"] == "direct", (q, a["answer"])
        assert a["citationIds"] and a["sources"]
        for c in a["citations"]:
            assert c["excerpt"] and c["url"].startswith("https://") and c["verify_ok"] == 1
            assert c["evidence_id"] in kb.evidence


def test_A07_question_validation_errors(http):
    assert_error(http.post("/api/v1/questions", json={"question": ""}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "   "}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "x" * 501}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "hi", "lang": "fr"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "hi", "building_id": "nope"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "hi", "focus_building_id": "nope"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", content=b"{not json", headers={"Content-Type": "application/json"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/questions", json={"question": "hi", "transcript_id": "tr_missing"}), 422, "VALIDATION_ERROR")


def test_A08_answer_shape_and_statuses(http):
    a = http.post("/api/v1/questions", json={"question": "巴公房子是哪一年建成的？"}).json()
    assert a["status"] == "direct" and a["language"] == "zh"
    assert {"answer", "language", "status", "claims", "citationIds", "sources", "conversationToken"} <= set(a)
    assert all(c["citationIds"] for c in a["claims"] if c["kind"] == "fact")
    u = http.post("/api/v1/questions", json={"question": "Who laid the first brick of Bagong House?"}).json()
    assert u["status"] == "unknown" and u["answer"].startswith("No reliable information is currently available")
    assert u["citationIds"] == [] or all(c["kind"] != "fact" or c["citationIds"] for c in u["claims"])
    c = http.post("/api/v1/questions", json={"question": "那家银行是哪年公布为文物保护单位的？"}).json()
    assert c["status"] == "clarify" and len(c["clarifyOptions"]) == 3
    f = http.post("/api/v1/questions", json={"question": "那家银行是哪年公布为文物保护单位的？", "focus_building_id": "yokohama"}).json()
    assert f["status"] in ("direct", "unknown") and f["building"]["id"] == "yokohama"


def test_A09_conversation_owner_isolation_and_delete(http):
    a = http.post("/api/v1/questions", json={"question": "德明饭店在哪里？"}).json()
    cid, tok = a["conversationId"], a["conversationToken"]
    follow = http.post("/api/v1/questions", json={"question": "它是什么级别的文物？", "conversation_id": cid},
                       headers={"X-Conversation-Token": tok}).json()
    assert follow["building"]["id"] == "deming" and follow["status"] == "direct"
    assert_error(http.get(f"/api/v1/conversations/{cid}"), 401, "UNAUTHORIZED")
    assert_error(http.get(f"/api/v1/conversations/{cid}", headers={"X-Conversation-Token": "wrong"}), 403, "FORBIDDEN")
    v = http.get(f"/api/v1/conversations/{cid}", headers={"X-Conversation-Token": tok}).json()
    assert len(v["turns"]) == 2 and "conversationToken" not in json.dumps(v)
    assert_error(http.post("/api/v1/questions", json={"question": "hi", "conversation_id": cid}, headers={"X-Conversation-Token": "x"}), 403, "FORBIDDEN")
    assert http.delete(f"/api/v1/conversations/{cid}", headers={"X-Conversation-Token": tok}).status_code == 200
    assert_error(http.get(f"/api/v1/conversations/{cid}", headers={"X-Conversation-Token": tok}), 404, "NOT_FOUND")


def test_A10_idempotent_retry_and_concurrent_duplicates(http):
    a = http.post("/api/v1/questions", json={"question": "汉口汇丰银行旧址在哪里？"}).json()
    cid, tok = a["conversationId"], a["conversationToken"]
    key = uuid.uuid4().hex
    h = {"X-Conversation-Token": tok, "Idempotency-Key": key}
    body = {"question": "它是什么级别？", "conversation_id": cid}
    with cf.ThreadPoolExecutor(6) as ex:
        rs = list(ex.map(lambda _: http.post("/api/v1/questions", json=body, headers=h), range(6)))
    assert all(r.status_code == 200 for r in rs), [r.text for r in rs]
    assert len({r.json()["turnId"] for r in rs}) == 1
    v = http.get(f"/api/v1/conversations/{cid}", headers={"X-Conversation-Token": tok}).json()
    assert len(v["turns"]) == 2


def test_A11_concurrent_independent_questions(http):
    qs = ["巴公房子有几层？", "Where is the Deming Hotel?", "汉口上海路天主堂在哪？", "What level is Jingming Building?"] * 5
    with cf.ThreadPoolExecutor(10) as ex:
        rs = list(ex.map(lambda q: http.post("/api/v1/questions", json={"question": q}), qs))
    assert [r.status_code for r in rs] == [200] * len(qs)
    assert all(r.json()["status"] == "direct" for r in rs)


def test_A12_sources(http):
    items = http.get("/api/v1/sources").json()["items"]
    assert len(items) >= 12 and all(s["verify_ok"] == 1 for s in items)
    s = http.get("/api/v1/sources/S-WH-BAGONG").json()
    assert s["url"].startswith("https://www.wuhan.gov.cn/")
    ev = {e["id"]: e for e in s["evidence"]}
    assert "E-BG-HIST-1" in ev and "1910" in ev["E-BG-HIST-1"]["excerpt"]
    # each fact's value appears verbatim in at least one of the excerpts that support it (others may corroborate)
    by_fact = {}
    for e in s["evidence"]:
        for f in e["facts"]:
            by_fact.setdefault(f["id"], (f["value"], []))[1].append(e["excerpt"])
    assert all(any(v in ex for ex in exs) for v, exs in by_fact.values()), by_fact
    assert_error(http.get("/api/v1/sources/S-NOPE"), 404, "NOT_FOUND")


def test_A13_synthesize_returns_real_wav_bytes_with_hash(http):
    m = http.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "en", "text": "Bagong House was completed in 1910."}).json()
    assert m["mime"] == "audio/wav" and m["durationMs"] > 500
    r = http.get(m["url"])
    assert r.status_code == 200 and r.content[:4] == b"RIFF" and r.content[8:12] == b"WAVE"
    assert hashlib.sha256(r.content).hexdigest() == m["sha256"] == r.headers["X-Content-SHA256"]
    assert 'filename="speech.wav"' in r.headers["content-disposition"]
    part = http.get(m["url"], headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    again = http.post("/api/v1/speech/synthesize", json={"kind": "text", "lang": "en", "text": "Bagong House was completed in 1910."}).json()
    assert again["cached"] and again["sha256"] == m["sha256"]


def test_A14_synthesize_validation(http):
    assert_error(http.post("/api/v1/speech/synthesize", json={"kind": "narration"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/speech/synthesize", json={"kind": "answer"}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/speech/synthesize", json={"kind": "answer", "turn_id": "turn_nope"}), 404, "NOT_FOUND")
    assert_error(http.post("/api/v1/speech/synthesize", json={"kind": "text", "text": " "}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/speech/synthesize", json={"kind": "sing"}), 422, "VALIDATION_ERROR")
    assert_error(http.get("/api/v1/audio/aud_nope"), 404, "NOT_FOUND")


def test_A15_transcribe_rejects_bad_uploads(http):
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("a.webm", b"", "audio/webm")}), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("a.webm", b"%PDF-1.4 fake", "audio/webm")}), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("a.wav", b"RIFF\x00\x00\x00\x00WAVEjunk", "audio/wav")}), 415, "UNSUPPORTED_MEDIA_TYPE")
    big = b"RIFF" + b"\x00" * (8 * 1024 * 1024 + 10)
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("a.wav", big, "audio/wav")}), 413, "PAYLOAD_TOO_LARGE")
    assert_error(http.post("/api/v1/speech/transcribe", files={"file": ("a.wav", b"RIFF", "audio/wav")}, data={"lang": "fr"}), 422, "VALIDATION_ERROR")


def test_A16_jobs_status_and_cancel(http, demo):
    r = http.post("/api/v1/judge/runs", json={"suite": "adhoc", "questions": [{"question": "巴公房子有几层？"}]}, headers=demo["h"]).json()
    job = http.get(f"/api/v1/jobs/{r['jobId']}", headers=demo["h"])
    assert job.status_code == 200 and job.json()["status"] in ("queued", "running", "succeeded")
    c = http.post(f"/api/v1/jobs/{r['jobId']}/cancel", headers=demo["h"])
    assert c.status_code in (200, 409)
    assert_error(http.get("/api/v1/jobs/job_nope", headers=demo["h"]), 404, "NOT_FOUND")


def test_A17_admin_requires_token(http):
    assert_error(http.post("/api/v1/admin/cleanup"), 401, "UNAUTHORIZED")
    assert_error(http.post("/api/v1/admin/cleanup", headers={"X-Admin-Token": "nope"}), 401, "UNAUTHORIZED")
    r = http.post("/api/v1/admin/cleanup", headers={"X-Admin-Token": "test-admin-token"})
    assert r.status_code == 200


def test_A18_request_id_echo_and_unknown_route(http):
    r = http.get("/api/v1/health", headers={"X-Request-Id": "abc123"})
    assert r.headers["X-Request-Id"] == "abc123"
    assert_error(http.get("/api/v1/does-not-exist"), 404, "NOT_FOUND")
