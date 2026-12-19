"""Re-score an exported benchmark report with the current scorer (backend/app/evaluator.py), using only the frozen
responses saved in its "raw" section. No question is re-asked and nothing reaches the question service.
Usage: python scripts/rescore_benchmark.py evidence/benchmark/<name>.json  -> prints old vs new verdict counts and
writes <name>-rescored.json next to it."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import evaluator  # noqa: E402


def main():
    src = Path(sys.argv[1]).resolve()
    d = json.loads(src.read_text(encoding="utf-8"))
    old, new, rows = Counter(), Counter(), []
    for it in d["raw"]:
        before = ((it.get("verdicts") or {}).get("auto") or {}).get("verdict")
        after = evaluator.score_item(it["caseId"], it["language"], it.get("response"), it.get("httpStatus"), it.get("expected"))
        old[before] += 1
        new[after["verdict"]] += 1
        rows.append({"caseId": it["caseId"], "before": before, "after": after["verdict"],
                     "failed": [c["check"] for c in after["checks"] if c["ok"] is False]})
    out = {"source": src.name, "note": "same frozen responses, re-scored with the current scorer; not a new run",
           "before": dict(old), "after": dict(new), "items": rows}
    dst = src.with_name(src.stem + "-rescored.json")
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(src.name, "before", dict(old), "after", dict(new), "->", dst.relative_to(ROOT))


if __name__ == "__main__":
    main()
