"""Background worker (separate process): python -m app.worker

Job types
* eval.run      : send each frozen-in-advance question to the real HTTP API (/api/v1/questions), store the raw
                  response, latency and errors, then freeze the run. The answer key is never loaded here.
* tts.prewarm   : synthesize narration audio for every building / language into the cache.
* files.cleanup : delete expired audio files and stale temp files.
"""
from __future__ import annotations

import json
import logging
import signal
import sys
import threading
import time
from typing import Optional

import httpx

from . import jobs
from .config import get_settings
from .db import connect, migrate, now_iso, tx

log = logging.getLogger("worker")
_stop = False


def internal_token(conn) -> str:
    row = conn.execute("SELECT value FROM kb_meta WHERE key='internal_token'").fetchone()
    return row[0] if row else ""


def run_eval(conn, job, client: httpx.Client) -> dict:
    payload = json.loads(job["payload_json"])
    run_id = payload["run_id"]
    run = conn.execute("SELECT * FROM eval_run WHERE id=?", (run_id,)).fetchone()
    if not run:
        return {"skipped": "run deleted"}
    conn.execute("UPDATE eval_run SET status='running' WHERE id=?", (run_id,))
    headers = {"X-Internal-Token": internal_token(conn), "X-Demo-Id": run["demo_id"] or ""}
    items = conn.execute("SELECT * FROM eval_item WHERE run_id=? ORDER BY seq", (run_id,)).fetchall()
    done = sum(1 for it in items if it["executed_at"])
    for it in items:
        if it["executed_at"]:
            continue                       # resume: keep results already frozen
        if jobs.heartbeat(conn, job["id"], done):
            conn.execute("UPDATE eval_run SET status='canceled' WHERE id=?", (run_id,))
            return {"canceled": True, "done": done}
        req = json.loads(it["request_json"])
        body = {"question": req["question"], "lang": "auto", "input_mode": req.get("input_mode", "text"), "engine": req.get("engine", "auto")}
        if req.get("transcript_id"):
            body["transcript_id"] = req["transcript_id"]
        started = now_iso()
        t0 = time.perf_counter()
        status, resp, err = None, None, None
        try:
            r = client.post("/api/v1/questions", json=body, headers={**headers, "Idempotency-Key": f"{run_id}:{it['case_id']}"}, timeout=60)
            status = r.status_code
            data = r.json()
            if status == 200:
                resp = data
            else:
                err = json.dumps(data.get("error", data), ensure_ascii=False)[:500]
        except httpx.HTTPError as exc:
            err = f"{type(exc).__name__}: {exc}"[:500]
        latency = int((time.perf_counter() - t0) * 1000)
        conn.execute("UPDATE eval_item SET response_json=?, http_status=?, latency_ms=?, error=?, started_at=?, executed_at=? WHERE run_id=? AND case_id=?",
                     (json.dumps(resp, ensure_ascii=False) if resp else None, status, latency, err, started, now_iso(), run_id, it["case_id"]))
        done += 1
    jobs.heartbeat(conn, job["id"], done)
    conn.execute("UPDATE eval_run SET status='frozen', frozen_at=? WHERE id=?", (now_iso(), run_id))
    return {"run_id": run_id, "executed": done}


def prewarm(conn) -> dict:
    from .main_services import synthesize_narration
    n = 0
    for b in conn.execute("SELECT id FROM building").fetchall():
        for lang in ("zh", "en"):
            synthesize_narration(conn, b[0], lang)
            n += 1
    return {"narrations": n}


def cleanup(conn) -> dict:
    from .main_services import cleanup_files
    return cleanup_files(conn)


def process_one(conn, client: Optional[httpx.Client] = None) -> Optional[str]:
    job = jobs.claim(conn)
    if not job:
        return None
    try:
        if job["type"] == "eval.run":
            own = client is None
            c = client or httpx.Client(base_url=get_settings().api_base_for_worker)
            try:
                result = run_eval(conn, job, c)
            finally:
                if own:
                    c.close()
        elif job["type"] == "tts.prewarm":
            result = prewarm(conn)
        elif job["type"] == "files.cleanup":
            result = cleanup(conn)
        else:
            raise RuntimeError(f"unknown job type {job['type']}")
        jobs.finish(conn, job["id"], result)
        return "succeeded"
    except Exception as exc:  # keep the error, retry with backoff
        log.exception("job %s failed", job["id"])
        return jobs.fail(conn, job["id"], f"{type(exc).__name__}: {exc}")


HEARTBEAT_EVERY_S = 5.0


def _beat(conn) -> None:
    conn.execute("INSERT INTO kb_meta(key, value) VALUES ('worker_heartbeat', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (now_iso(),))


def _heartbeat_loop() -> None:
    """Keep the worker's heartbeat fresh while a long job runs (a model-path eval question can take ~30 s), so /ready
    does not report a busy worker as not running. Own connection; stops with the worker."""
    hb = connect()
    while not _stop:
        try:
            _beat(hb)
        except Exception:
            log.exception("heartbeat write failed")
        time.sleep(HEARTBEAT_EVERY_S)
    hb.close()


def main() -> int:
    global _stop
    logging.basicConfig(level=logging.INFO, format="%(asctime)s worker %(levelname)s %(message)s")
    conn = connect()
    migrate(conn)
    s = get_settings()
    log.info("worker started env=%s db=%s api=%s", s.env, s.db_path.name, s.api_base_for_worker)

    def stop(*_):
        global _stop
        _stop = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    last_cleanup = 0.0
    threading.Thread(target=_heartbeat_loop, name="worker-heartbeat", daemon=True).start()
    while not _stop:
        try:
            n = jobs.recover_stale(conn)
            if n:
                log.info("re-queued %d stale job(s)", n)
            _beat(conn)
            if time.time() - last_cleanup > 600:
                with tx(conn):
                    jobs.enqueue(conn, "files.cleanup", {}, max_attempts=1)
                last_cleanup = time.time()
            res = process_one(conn)
            if res is None:
                time.sleep(0.5)
        except Exception:
            log.exception("worker loop error")
            time.sleep(2)
    log.info("worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
