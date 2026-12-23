#!/usr/bin/env bash
# Checks against REAL external things (kept out of test-all.sh because they need the network or make paid calls):
#  1. re-fetch every cited source page and confirm each stored excerpt is still on it (var/test-reports/source-recheck.json)
#  2. the model service selected by LLM_PROVIDER in .env, SAIG gateway or Volcengine Ark (paid): R01-R05 in
#     backend/tests/test_saig_real.py; the number of calls made is counted from the call log and written, with the
#     provider and model, to var/test-reports/saig-real.json
#  3. Doubao TTS (paid): VR01-VR02 in backend/tests/test_volc_real.py, one Chinese and one English sentence;
#     the number of TTS requests is written to var/test-reports/volc-real.json. Doubao ASR is not called (not granted).
# Key values are never printed. Real local ASR (faster-whisper) + TTS (macOS say) round trips run in test-all.sh.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/var/test-reports"; mkdir -p "$OUT"
cd "$ROOT"
set +x

# the three parts do not depend on each other: they run at the same time and their output is shown one after another
part_sources() {
echo "## 1/3 online source re-verification"
backend/.venv/bin/python scripts/verify_sources.py --out "$OUT/source-recheck.json"
}

part_model() {
local rc=0
# "<state> <provider> <model>", as the app itself reads .env; no key value is printed
read -r LLM_STATE LLM_ID LLM_MODEL <<<"$(cd backend && APP_ENV=development .venv/bin/python -c \
  'from app import llm; c = llm.load_config(); print(c.state, c.provider, c.model or "-")')"
echo "## 2/3 model service: $LLM_ID $LLM_MODEL (real calls)"
if [ "$LLM_STATE" = configured ]; then
  ( cd backend && SAIG_REAL=1 APP_ENV=test .venv/bin/python -m pytest -q -p no:cacheprovider -s tests/test_saig_real.py \
      -W ignore::DeprecationWarning --junitxml="$OUT/saig-real-junit.xml" ) | tee "$OUT/saig-real.log"
  src=${PIPESTATUS[0]}
  calls=$(grep -o 'calls=[0-9]*' "$OUT/saig-real.log" | tail -1 | cut -d= -f2)
  # R05 adds one call with an invalid key, after the last calls= line
  backend/.venv/bin/python - "$OUT" "$src" "$LLM_ID" "$LLM_MODEL" <<'PY'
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
rep = {"provider": sys.argv[3], "model": sys.argv[4], "tests": cases, "gateway_calls": total, "calls_per_test_logged": per, "exit": rc}
json.dump(rep, open(f"{out}/saig-real.json", "w"), indent=1)
print(f"model service ({sys.argv[3]} {sys.argv[4]}) real checks: {sum(c['result']=='passed' for c in cases)}/{len(cases)} passed; calls made: {total}")
PY
  [ "$src" -ne 0 ] && rc=1
else
  echo "model service $LLM_ID: $LLM_STATE — its checks are blocked (no call made); see LLM_PROVIDER in .env.example"
fi
return $rc
}

part_tts() {
local rc=0
echo "## 3/3 Doubao TTS (real calls: one Chinese and one English sentence)"
if grep -qE '^VOLC_TTS_API_KEY=.+' .env 2>/dev/null; then
  ( cd backend && VOLC_REAL=1 APP_ENV=test .venv/bin/python -m pytest -q -p no:cacheprovider -s tests/test_volc_real.py \
      -W ignore::DeprecationWarning --junitxml="$OUT/volc-real-junit.xml" ) | tee "$OUT/volc-real.log"
  vrc=${PIPESTATUS[0]}
  backend/.venv/bin/python - "$OUT" "$vrc" <<'PY'
import json, re, sys, xml.etree.ElementTree as ET
out, rc = sys.argv[1], int(sys.argv[2])
log = open(f"{out}/volc-real.log", encoding="utf-8").read()
per = [int(x) for x in re.findall(r"requests=(\d+)", log)]
t = ET.parse(f"{out}/volc-real-junit.xml").getroot()
s = t if t.tag == "testsuite" else t.find("testsuite")
cases = [{"name": c.get("name"), "result": "failed" if c.find("failure") is not None or c.find("error") is not None
          else "skipped" if c.find("skipped") is not None else "passed"} for c in s.iter("testcase")]
lines = re.findall(r"lang=\w+ seconds=[\d.]+ voice=\S+", log)
rep = {"provider": "Doubao TTS (Volcengine), doubao-seed-tts-3.0", "tests": cases, "tts_requests": sum(per),
       "per_test": lines, "asr": "not called: on 2026-12-19 the same key was refused the flash ASR resource (403 45000030), see evidence/volc/probe.json",
       "exit": rc}
json.dump(rep, open(f"{out}/volc-real.json", "w"), indent=1)
print(f"Doubao TTS real checks: {sum(c['result']=='passed' for c in cases)}/{len(cases)} passed; TTS requests sent: {sum(per)}")
PY
  [ "$vrc" -ne 0 ] && rc=1
else
  echo "VOLC_TTS_API_KEY: not configured — Doubao TTS checks blocked (no call made)"
fi
echo "Doubao ASR: not called (the key is not granted volc.bigasr.auc_turbo; see evidence/volc/probe.json)"
return $rc
}

part_sources >"$OUT/real-1.log" 2>&1 & P1=$!
part_model >"$OUT/real-2.log" 2>&1 & P2=$!
part_tts >"$OUT/real-3.log" 2>&1 & P3=$!
rc=0
wait $P1 || rc=1; cat "$OUT/real-1.log"
wait $P2 || rc=1; cat "$OUT/real-2.log"
wait $P3 || rc=1; cat "$OUT/real-3.log"
exit $rc
