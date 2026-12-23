#!/usr/bin/env python3
"""Step 1 of the blind evaluation: send ONLY the questions (tests/blind/blind-questions.csv) to the real API, each in a
fresh conversation with no page context (so --workers N may send N at a time), and freeze the raw responses + retrieval evidence to a JSON file.
This script never opens the key. Usage: python3 scripts/run_blind.py [--api http://127.0.0.1:8123] [--out evidence/blind]"""
import argparse
import csv
import datetime as dt
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def post(api, path, body, max_waits=3):
    """POST once; on our own service's 429 wait for Retry-After (capped at 65 s) and resend, at most max_waits times.
    The latency reported is that of the request that was answered."""
    for attempt in range(max_waits + 1):
        req = urllib.request.Request(api + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read()), int((time.perf_counter() - t0) * 1000)
        except urllib.error.HTTPError as e:
            data = json.loads(e.read() or b"{}")
            if e.code == 429 and attempt < max_waits:
                wait = min(65, int(e.headers.get("Retry-After") or 30))
                print(f"  429 from the service, waiting {wait}s", flush=True)
                time.sleep(wait)
                continue
            return e.code, data, int((time.perf_counter() - t0) * 1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8123")
    ap.add_argument("--questions", default=str(ROOT / "tests/blind/blind-questions.csv"))
    ap.add_argument("--out", default=str(ROOT / "evidence/blind"))
    ap.add_argument("--name", default="", help="output prefix, e.g. run1-saig -> <out>/run1-saig-frozen.json")
    ap.add_argument("--engine", default="auto", choices=["auto", "rule", "saig"], help="answer path to request (rule | saig)")
    ap.add_argument("--workers", type=int, default=1, help="questions in flight at once; each is its own conversation")
    a = ap.parse_args()
    with open(a.questions, encoding="utf-8-sig", newline="") as f:
        qs = list(csv.DictReader(f))
    ready = json.loads(urllib.request.urlopen(a.api + "/api/v1/ready", timeout=10).read())

    def ask(q):
        status, resp, ms = post(a.api, "/api/v1/questions", {"question": q["question"], "lang": "auto", "engine": a.engine})
        resp.pop("conversationToken", None)
        print(f"{q['id']} {status} {resp.get('status')} {(resp.get('generation') or {}).get('path', '-')} {ms}ms", flush=True)
        return {"id": q["id"], "language": q["language"], "question": q["question"], "httpStatus": status, "latencyMs": ms,
                      "executedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "response": resp}

    with ThreadPoolExecutor(max(1, a.workers)) as pool:
        items = list(pool.map(ask, qs))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    frozen = {"frozenAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "api": a.api,
              "env": {k: ready.get(k) for k in ("env", "version", "git")}, "knowledge": ready["checks"]["knowledge"],
              "mode": "real-local", "engine": a.engine, "workers": a.workers, "questionsFile": str(Path(a.questions).resolve().relative_to(ROOT)), "items": items}
    path = out / (a.name + "-frozen.json" if a.name else "blind-frozen.json")
    path.write_text(json.dumps(frozen, ensure_ascii=False, indent=1), encoding="utf-8")
    print("frozen ->", path.resolve().relative_to(ROOT))


if __name__ == "__main__":
    main()
