#!/usr/bin/env python3
"""Run the 20 benchmark questions through the judge flow exactly like the /judge page does, and save the reports.
1) create an isolated demo  2) POST /judge/runs (only question/lang go to QA; the worker executes and freezes)
3) POST /score (separate evaluator reads answer-key.csv)  4) download JSON / CSV / HTML reports into evidence/benchmark/.
The demo token is used in memory only and never written to the reports.
Usage: python3 scripts/export_benchmark.py [--api http://127.0.0.1:8123]"""
import argparse
import json
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def call(api, path, method="GET", body=None, headers=None, raw=False):
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(api + path, data=json.dumps(body).encode() if body is not None else None, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
        return data if raw else json.loads(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8123")
    a = ap.parse_args()
    demo = call(a.api, "/api/v1/judge/demos", "POST", {"label": "benchmark export"})
    h = {"X-Demo-Token": demo["token"]}
    run = call(a.api, "/api/v1/judge/runs", "POST", {"suite": "benchmark"}, {**h, "Idempotency-Key": str(uuid.uuid4())})
    for _ in range(240):
        v = call(a.api, f"/api/v1/judge/runs/{run['runId']}", headers=h)
        if v.get("frozenAt"):
            break
        time.sleep(0.5)
    else:
        raise SystemExit("run did not freeze in time")
    v = call(a.api, f"/api/v1/judge/runs/{run['runId']}/score", "POST", headers=h)
    out = ROOT / "evidence" / "benchmark"
    out.mkdir(parents=True, exist_ok=True)
    for fmt in ("json", "csv", "html"):
        data = call(a.api, f"/api/v1/judge/runs/{run['runId']}/report?format={fmt}", headers=h, raw=True)
        assert demo["token"].encode() not in data
        (out / f"benchmark-report.{fmt}").write_bytes(data)
    print(json.dumps(v["summary"], ensure_ascii=False))
    print("saved evidence/benchmark/benchmark-report.{json,csv,html}  run", run["runId"], "demo", demo["id"])


if __name__ == "__main__":
    main()
