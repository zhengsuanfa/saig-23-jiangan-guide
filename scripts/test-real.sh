#!/usr/bin/env bash
# Checks against REAL external things (kept out of test-all.sh because they need the network or make paid calls):
#  1. re-fetch every cited source page and confirm each stored excerpt is still on it (var/test-reports/source-recheck.json)
#  2. SAIG gateway (paid): R01-R05 in backend/tests/test_saig_real.py, against the gateway configured in .env; the number
#     of gateway calls made is counted from the call log and written to var/test-reports/saig-real.json
#  3. other paid providers (Volcengine TTS): reported as configured / not configured only; not used by this build
# Key values are never printed. Real local ASR (faster-whisper) + TTS (macOS say) round trips run in test-all.sh.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/var/test-reports"; mkdir -p "$OUT"
cd "$ROOT"
echo "## 1/3 online source re-verification"
backend/.venv/bin/python scripts/verify_sources.py --out "$OUT/source-recheck.json"
rc=$?
echo "## 2/3 SAIG gateway (real calls)"
set +x
if grep -qE '^SAIG_API_KEY=.+' .env 2>/dev/null && grep -qE '^SAIG_BASE_URL=.+' .env && grep -qE '^SAIG_MODEL=.+' .env; then
  ( cd backend && SAIG_REAL=1 APP_ENV=test .venv/bin/python -m pytest -q -p no:cacheprovider -s tests/test_saig_real.py \
      -W ignore::DeprecationWarning --junitxml="$OUT/saig-real-junit.xml" ) | tee "$OUT/saig-real.log"
  src=${PIPESTATUS[0]}
  calls=$(grep -o 'calls=[0-9]*' "$OUT/saig-real.log" | tail -1 | cut -d= -f2)
  # R05 adds one call with an invalid key, after the last calls= line
  backend/.venv/bin/python - "$OUT" "$src" <<'PY'
import json, re, sys, xml.etree.ElementTree as ET
out, rc = sys.argv[1], int(sys.argv[2])
log = open(f"{out}/saig-real.log", encoding="utf-8").read()
per = [int(x) for x in re.findall(r"calls=(\d+)", log)]
t = ET.parse(f"{out}/saig-real-junit.xml").getroot()
s = t if t.tag == "testsuite" else t.find("testsuite")
cases = [{"name": c.get("name"), "result": "failed" if c.find("failure") is not None or c.find("error") is not None
          else "skipped" if c.find("skipped") is not None else "passed"} for c in s.iter("testcase")]
# each test uses its own database, so per-test counts add up; R05 makes exactly one call
total = sum(per) + (1 if any(c["name"].startswith("test_R05") and c["result"] == "passed" for c in cases) else 0)
rep = {"tests": cases, "gateway_calls": total, "calls_per_test_logged": per, "exit": rc}
json.dump(rep, open(f"{out}/saig-real.json", "w"), indent=1)
print(f"SAIG real checks: {sum(c['result']=='passed' for c in cases)}/{len(cases)} passed; gateway calls made: {total}")
PY
  [ "$src" -ne 0 ] && rc=1
else
  echo "SAIG_BASE_URL / SAIG_API_KEY / SAIG_MODEL: not configured — SAIG checks blocked (no call made)"
fi
echo "## 3/3 other providers"
for v in VOLC_TTS_API_KEY VOLC_TTS_APP_ID; do
  if grep -qE "^$v=.+" .env 2>/dev/null; then echo "$v: set (not used by this build)"; else echo "$v: not configured"; fi
done
exit $rc
