"""J-xx: judge workflow over real HTTP with the real worker: blind run -> freeze -> separate scoring -> review -> export.
Also demo isolation, reset scope, material import validation and the answer-key firewall."""
import csv
import io
import json
import time
from pathlib import Path

from tests.test_api import assert_error

BACKEND = Path(__file__).resolve().parents[1]


def wait_frozen(http, run_id, h, seconds=120):
    t0 = time.time()
    while time.time() - t0 < seconds:
        v = http.get(f"/api/v1/judge/runs/{run_id}", headers=h).json()
        if v["frozenAt"] or v["status"] in ("failed", "canceled"):
            return v
        time.sleep(0.5)
    raise AssertionError("run did not freeze")


def test_J01_requires_demo_token(http):
    assert_error(http.post("/api/v1/judge/runs", json={"suite": "benchmark"}), 401, "UNAUTHORIZED")
    assert_error(http.get("/api/v1/judge/runs", headers={"X-Demo-Token": "bad"}), 401, "UNAUTHORIZED")


def test_J02_public_overview_and_materials_without_token(http):
    ov = http.get("/api/v1/judge/overview").json()
    assert ov["case"] == "#23" and len(ov["script"]) == 5 and ov["rubric"]
    cases = http.get("/api/v1/judge/cases").json()["items"]
    assert len(cases) == 20 and sum(1 for c in cases if c["type"] == "refusal") == 2
    for name, ctype in (("questions.csv", "text/csv"), ("cases.json", "application/json"), ("kit.zip", "application/zip")):
        r = http.get(f"/api/v1/judge/materials/{name}")
        assert r.status_code == 200 and r.headers["content-type"].startswith(ctype), name
        assert r.headers.get("X-Content-SHA256")
    assert_error(http.get("/api/v1/judge/materials/..%2F.env"), 404, "NOT_FOUND")


def test_J03_benchmark_blind_run_freeze_then_score(http, demo, worker):
    r = http.post("/api/v1/judge/runs", json={"suite": "benchmark"}, headers=demo["h"])
    assert r.status_code == 202, r.text
    run_id = r.json()["runId"]
    early = http.post(f"/api/v1/judge/runs/{run_id}/score", headers=demo["h"])
    if early.status_code != 200:   # scoring is refused until answers are frozen
        assert_error(early, 409, "CONFLICT")
    v = wait_frozen(http, run_id, demo["h"])
    assert v["status"] == "frozen" and len(v["items"]) == 20
    assert all(it["executedAt"] and it["httpStatus"] == 200 for it in v["items"])
    # the frozen request never contained any expected answer
    from app.db import connect
    c = connect()
    reqs = [json.loads(x[0]) for x in c.execute("SELECT request_json FROM eval_item WHERE run_id=?", (run_id,))]
    c.close()
    assert all(set(q) <= {"question", "lang", "input_mode", "transcript_id", "engine"} for q in reqs)
    assert all(q.get("engine", "auto") in ("auto", "rule", "saig") for q in reqs)     # path selector only, never answer data
    s = http.post(f"/api/v1/judge/runs/{run_id}/score", headers=demo["h"]).json()
    assert s["status"] == "scored"
    summ = s["summary"]
    assert summ["executed"] == 20 and summ["untested"] == 0
    # engineering target: every objective check passes, both refusals are correct, no wrong refusal
    failing = [(it["caseId"], [c for c in it["verdicts"]["auto"]["checks"] if c["ok"] is False]) for it in s["items"]
               if it["verdicts"]["auto"]["verdict"] != "pass"]
    assert not failing, failing
    assert summ["unknown_answers"] == 2 and summ["wrong_refusals"] == 0
    # human review is separate and recorded
    rv = http.post(f"/api/v1/judge/runs/{run_id}/reviews", json={"case_id": "23-01", "verdict": "pass", "note": "核对 1910 建成"}, headers=demo["h"]).json()
    assert rv["summary"]["human_reviewed"] == 1
    # exports
    j = http.get(f"/api/v1/judge/runs/{run_id}/report", params={"format": "json"}, headers=demo["h"])
    assert j.status_code == 200 and "示例分不是老师打分" in j.json()["meta"]["note"]
    cs = http.get(f"/api/v1/judge/runs/{run_id}/report", params={"format": "csv"}, headers=demo["h"])
    assert cs.headers["content-type"].startswith("text/csv") and "attachment" in cs.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(cs.content.decode("utf-8-sig"))))
    assert any("示例分不是老师打分" in ",".join(r) for r in rows[:3])
    data_rows = [r for r in rows if r and r[0].startswith("23-")]
    assert len(data_rows) == 20
    html = http.get(f"/api/v1/judge/runs/{run_id}/report", params={"format": "html"}, headers=demo["h"])
    assert html.headers["content-type"].startswith("text/html") and "示例分不是老师打分" in html.text
    assert "conversationToken" not in j.text and demo["token"] not in j.text


def test_J04_demo_isolation_and_reset_scope(http, demo, worker):
    other = http.post("/api/v1/judge/demos", json={"label": "other"}).json()
    oh = {"X-Demo-Token": other["token"]}
    r = http.post("/api/v1/judge/runs", json={"suite": "benchmark", "case_ids": ["23-19"]}, headers=oh).json()
    wait_frozen(http, r["runId"], oh)
    # the session demo cannot see or score the other demo's run
    assert_error(http.get(f"/api/v1/judge/runs/{r['runId']}", headers=demo["h"]), 403, "FORBIDDEN")
    assert_error(http.post(f"/api/v1/judge/runs/{r['runId']}/score", headers=demo["h"]), 403, "FORBIDDEN")
    assert_error(http.get(f"/api/v1/judge/demos/{other['id']}", headers=demo["h"]), 403, "FORBIDDEN")
    assert_error(http.delete(f"/api/v1/judge/demos/{other['id']}", params={"confirm": "RESET"}, headers=demo["h"]), 403, "FORBIDDEN")
    # reset needs explicit confirmation and only clears that demo
    mine_before = http.get(f"/api/v1/judge/demos/{demo['id']}", headers=demo["h"]).json()
    assert_error(http.delete(f"/api/v1/judge/demos/{other['id']}", params={"confirm": "yes"}, headers=oh), 422, "VALIDATION_ERROR")
    d = http.delete(f"/api/v1/judge/demos/{other['id']}", params={"confirm": "RESET"}, headers=oh).json()
    assert d["deleted"]["runs"] == 1 and d["state"]["runs"] == 0
    mine_after = http.get(f"/api/v1/judge/demos/{demo['id']}", headers=demo["h"]).json()
    assert mine_after["runs"] == mine_before["runs"]
    assert http.get("/api/v1/buildings").json()["items"]   # knowledge untouched


def test_J05_material_import_and_run_needs_human_review(http, demo, worker):
    good = "id,language,question\n1,zh,汉口电话局旧址在哪里？\n2,en,Who designed the Hankou Telephone Bureau?\n".encode("utf-8")
    m = http.post("/api/v1/judge/materials", files={"file": ("new.csv", good, "text/csv")}, headers=demo["h"])
    assert m.status_code == 201, m.text
    mid = m.json()["id"]
    r = http.post("/api/v1/judge/runs", json={"suite": f"material:{mid}"}, headers=demo["h"]).json()
    v = wait_frozen(http, r["runId"], demo["h"])
    s = http.post(f"/api/v1/judge/runs/{r['runId']}/score", headers=demo["h"]).json()
    assert all(it["verdicts"]["auto"]["verdict"] == "needs_review" for it in s["items"])
    st = {it["question"]: it["response"]["status"] for it in v["items"]}
    assert st["汉口电话局旧址在哪里？"] == "direct" and st["Who designed the Hankou Telephone Bureau?"] == "unknown"
    assert_error(http.post("/api/v1/judge/materials", files={"file": ("x.zip", b"PK\x03\x04zz", "application/zip")}, headers=demo["h"]), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(http.post("/api/v1/judge/materials", files={"file": ("x.csv", "question\n你好\n".encode("gbk"), "text/csv")}, headers=demo["h"]), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(http.post("/api/v1/judge/materials", files={"file": ("x.csv", b"id,text\n1,hi\n", "text/csv")}, headers=demo["h"]), 422, "VALIDATION_ERROR")
    assert_error(http.post("/api/v1/judge/materials", files={"file": ("x.csv", b"question\n" + b"a" * 300000, "text/csv")}, headers=demo["h"]), 413, "PAYLOAD_TOO_LARGE")


def test_J06_idempotent_run_creation(http, demo, worker):
    h = dict(demo["h"], **{"Idempotency-Key": "run-once-1"})
    a = http.post("/api/v1/judge/runs", json={"suite": "benchmark", "case_ids": ["23-02"]}, headers=h).json()
    b = http.post("/api/v1/judge/runs", json={"suite": "benchmark", "case_ids": ["23-02"]}, headers=h).json()
    assert a["runId"] == b["runId"] and b.get("idempotentReplay")
    wait_frozen(http, a["runId"], demo["h"])


def test_J07_answer_key_firewall_static():
    """The answer key is read only by evaluator.py, which no QA module imports."""
    app_dir = BACKEND / "app"
    for name in ("retrieval.py", "compose.py", "qa.py", "kb.py", "textnorm.py", "main_services.py", "speech.py"):
        src = (app_dir / name).read_text(encoding="utf-8")
        assert "answer-key" not in src and "evaluator" not in src and "load_answer_key" not in src, name
    readers = [p.name for p in app_dir.glob("*.py") if "answer-key.csv" in p.read_text(encoding="utf-8")]
    assert readers == ["evaluator.py"] or sorted(readers) == ["evaluator.py", "main.py"]
