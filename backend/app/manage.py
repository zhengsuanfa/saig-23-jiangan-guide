"""Command line maintenance: `python -m app.manage init | reset-demo | status`.

init        apply migrations and (re)seed the knowledge base from backend/data/knowledge.json
reset-demo  delete demo sessions, conversations, transcripts, judge runs, imported materials, jobs and cached audio
            of THIS environment (dev or test, chosen by APP_ENV), then re-seed. Knowledge data is never deleted.
status      print counts
"""
from __future__ import annotations

import json
import shutil
import sys

from . import kb as kbmod
from .config import get_settings
from .db import connect, migrate, tx

DEMO_TABLES = ["citation", "turn", "conversation", "transcript", "audio", "eval_verdict", "eval_item", "eval_run",
               "judge_material", "job", "demo_session"]


def counts(conn) -> dict:
    return {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in DEMO_TABLES + ["building", "fact", "source", "evidence"]}


def main(argv: list) -> int:
    cmd = argv[1] if len(argv) > 1 else "status"
    s = get_settings()
    s.files_dir.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        migrate(conn)
        if cmd == "init":
            info = kbmod.seed(conn)
            print(json.dumps({"env": s.env, "db": str(s.db_path), "seeded": info}, ensure_ascii=False))
        elif cmd == "reset-demo":
            before = counts(conn)
            with tx(conn):
                for t in DEMO_TABLES:
                    conn.execute(f"DELETE FROM {t}")
                conn.execute("DELETE FROM kb_meta WHERE key='worker_heartbeat'")
            audio_dir = s.files_dir / "audio"
            if audio_dir.exists():
                shutil.rmtree(audio_dir)
            kbmod.seed(conn)
            print(json.dumps({"env": s.env, "db": str(s.db_path), "before": before, "after": counts(conn)}, ensure_ascii=False))
        elif cmd == "status":
            print(json.dumps({"env": s.env, "db": str(s.db_path), "counts": counts(conn)}, ensure_ascii=False))
        else:
            print(__doc__)
            return 2
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
