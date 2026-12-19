"""Durable job queue in SQLite. A separate worker process (app.worker) claims jobs; running jobs whose
heartbeat went stale (worker crashed / restarted) are re-queued, and eval items already executed are kept,
so a run resumes where it stopped. Failed jobs retry with exponential backoff up to max_attempts."""
from __future__ import annotations

import json
import sqlite3
from typing import Optional

from .db import new_id, now_iso, tx
from .errors import ApiError

STALE_SECONDS = 30


def enqueue(conn: sqlite3.Connection, type_: str, payload: dict, demo_id: Optional[str] = None,
            idempotency_key: Optional[str] = None, max_attempts: int = 3, total: int = 0) -> str:
    if idempotency_key:
        row = conn.execute("SELECT id FROM job WHERE idempotency_key=?", (idempotency_key,)).fetchone()
        if row:
            return row[0]
    jid = new_id("job")
    conn.execute(
        "INSERT INTO job(id, type, status, payload_json, attempts, max_attempts, run_after, idempotency_key, demo_id, created_at, updated_at, total)"
        " VALUES (?,?, 'queued', ?, 0, ?, ?, ?, ?, ?, ?, ?)",
        (jid, type_, json.dumps(payload, ensure_ascii=False), max_attempts, now_iso(), idempotency_key, demo_id, now_iso(), now_iso(), total))
    return jid


def recover_stale(conn: sqlite3.Connection) -> int:
    cur = conn.execute("UPDATE job SET status='queued', updated_at=?, error='recovered after stale heartbeat' "
                       "WHERE status='running' AND (heartbeat_at IS NULL OR heartbeat_at < ?)", (now_iso(), now_iso(-STALE_SECONDS)))
    return cur.rowcount


def claim(conn: sqlite3.Connection) -> Optional[sqlite3.Row]:
    with tx(conn):
        row = conn.execute("SELECT id FROM job WHERE status='queued' AND run_after <= ? ORDER BY created_at LIMIT 1", (now_iso(),)).fetchone()
        if not row:
            return None
        conn.execute("UPDATE job SET status='running', attempts=attempts+1, heartbeat_at=?, updated_at=? WHERE id=? AND status='queued'",
                     (now_iso(), now_iso(), row[0]))
    return conn.execute("SELECT * FROM job WHERE id=?", (row[0],)).fetchone()


def heartbeat(conn: sqlite3.Connection, job_id: str, progress: Optional[int] = None) -> bool:
    if progress is None:
        conn.execute("UPDATE job SET heartbeat_at=?, updated_at=? WHERE id=?", (now_iso(), now_iso(), job_id))
    else:
        conn.execute("UPDATE job SET heartbeat_at=?, updated_at=?, progress=? WHERE id=?", (now_iso(), now_iso(), progress, job_id))
    row = conn.execute("SELECT cancel_requested FROM job WHERE id=?", (job_id,)).fetchone()
    return bool(row and row[0])


def finish(conn: sqlite3.Connection, job_id: str, result: dict) -> None:
    conn.execute("UPDATE job SET status='succeeded', result_json=?, error=NULL, updated_at=? WHERE id=?",
                 (json.dumps(result, ensure_ascii=False), now_iso(), job_id))


def fail(conn: sqlite3.Connection, job_id: str, error: str) -> str:
    row = conn.execute("SELECT attempts, max_attempts FROM job WHERE id=?", (job_id,)).fetchone()
    if row and row[0] < row[1]:
        delay = 2 ** row[0]
        conn.execute("UPDATE job SET status='queued', error=?, run_after=?, updated_at=? WHERE id=?",
                     (error[:500], now_iso(delay), now_iso(), job_id))
        return "queued"
    conn.execute("UPDATE job SET status='failed', error=?, updated_at=? WHERE id=?", (error[:500], now_iso(), job_id))
    return "failed"


def cancel(conn: sqlite3.Connection, job_id: str) -> str:
    row = conn.execute("SELECT status FROM job WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "任务不存在 / job not found")
    if row[0] == "queued":
        conn.execute("UPDATE job SET status='canceled', cancel_requested=1, updated_at=? WHERE id=?", (now_iso(), job_id))
        return "canceled"
    if row[0] == "running":
        conn.execute("UPDATE job SET cancel_requested=1, updated_at=? WHERE id=?", (now_iso(), job_id))
        return "cancel_requested"
    raise ApiError(409, "CONFLICT", f"任务已结束（{row[0]}），无法取消 / job already finished")


def view(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "type": row["type"], "status": row["status"], "attempts": row["attempts"], "maxAttempts": row["max_attempts"],
            "progress": row["progress"], "total": row["total"], "error": row["error"], "cancelRequested": bool(row["cancel_requested"]),
            "createdAt": row["created_at"], "updatedAt": row["updated_at"], "heartbeatAt": row["heartbeat_at"],
            "result": json.loads(row["result_json"]) if row["result_json"] else None}
