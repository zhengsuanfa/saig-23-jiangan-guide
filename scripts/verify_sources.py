"""Re-fetch every source page online and check each stored excerpt verbatim (whitespace-insensitive).

Writes backend/data/source-verification.json (timestamp, HTTP status, page sha256, per-excerpt result).
Network required; this is the "real external" check. Exit code 1 if any excerpt is not found.
Run:  backend/.venv/bin/python scripts/verify_sources.py [--out path]   (default path: backend/data/source-verification.json)
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.sourcecheck import check_excerpt, check_under, fetch, parse  # noqa: E402

kb = json.loads((ROOT / "backend" / "data" / "knowledge.json").read_text(encoding="utf-8"))
out = {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kb_version": kb["kb_version"], "sources": [], "evidence": []}
bad = 0
by_source = {}
for e in kb["evidence"]:
    by_source.setdefault(e["source_id"], []).append(e)


def get(s):
    try:
        return fetch(s["url"])
    except Exception as exc:
        return exc


with ThreadPoolExecutor(6) as pool:      # pages are fetched together; the checks below stay in order
    pages = list(pool.map(get, kb["sources"]))
for s, got in zip(kb["sources"], pages):
    rec = {"id": s["id"], "url": s["url"]}
    try:
        if isinstance(got, Exception):
            raise got
        status, page, digest = got
        text, rows = parse(page)
        rec.update(http_status=status, page_sha256=digest, ok=True)
    except Exception as exc:  # network/HTTP failure is reported, never hidden
        rec.update(http_status=None, ok=False, error=f"{type(exc).__name__}: {exc}")
        text, rows = "", []
    out["sources"].append(rec)
    for e in by_source.get(s["id"], []):
        ok = bool(rec["ok"]) and check_excerpt(e["excerpt"], text, rows, e["match"])
        if ok and e.get("under"):
            section = next(x["excerpt"] for x in kb["evidence"] if x["id"] == e["under"])
            ok = check_under(e["excerpt"], section, rows)
            if not ok:
                print(f"NOT UNDER SECTION {e['id']} -> {e['under']}", file=sys.stderr)
        out["evidence"].append({"id": e["id"], "source_id": s["id"], "ok": ok, "excerpt_sha256": e["excerpt_sha256"]})
        if not ok:
            bad += 1
            print(f"NOT FOUND {e['id']} in {s['url']}: {e['excerpt'][:60]}", file=sys.stderr)
OUT = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "backend" / "data" / "source-verification.json"
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"sources {sum(r['ok'] for r in out['sources'])}/{len(out['sources'])} reachable; evidence {len(out['evidence']) - bad}/{len(out['evidence'])} verified verbatim")
sys.exit(1 if bad else 0)
