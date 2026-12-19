#!/usr/bin/env bash
# Full local test run: backend pytest (own temp DB on 9123) -> frontend typecheck/build -> Playwright E2E against a fresh
# test stack (api 9123 / web 6123 / var/test). Prints a per-layer summary; exits non-zero if any layer fails.
# Does not call paid services. Real-network source re-verification is separate: scripts/test-real.sh
# If 9123/6123 are busy (e.g. another checkout running its tests), use free ports:
#   TEST_API_PORT=7231 TEST_WEB_PORT=7232 ./scripts/test-all.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$HOME/.local/node/bin" ] && export PATH="$HOME/.local/node/bin:$PATH"
OUT="$ROOT/var/test-reports"; mkdir -p "$OUT"
declare -a SUMMARY; FAILED=0
note() { SUMMARY+=("$1"); echo; echo "== $1"; }

for p in "${TEST_API_PORT:-9123}" "${TEST_WEB_PORT:-6123}"; do
  if lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $p is already in use; stop that service or set TEST_API_PORT / TEST_WEB_PORT to free ports" >&2; exit 3
  fi
done
echo "## 1/3 backend (unit, real-DB integration, API contract, judge, real local ASR/TTS, failures)"
( cd "$ROOT/backend" && .venv/bin/python -m pytest -q -p no:cacheprovider tests/ -W ignore::DeprecationWarning \
    --junitxml="$OUT/backend-junit.xml" ) | tee "$OUT/backend.log"
rc=${PIPESTATUS[0]}; [ $rc -ne 0 ] && FAILED=1
note "backend: $(tail -1 "$OUT/backend.log")"

echo "## 2/3 frontend typecheck + production build"
( cd "$ROOT/frontend" && npm run -s build ) >"$OUT/frontend-build.log" 2>&1
rc=$?; [ $rc -ne 0 ] && FAILED=1
note "frontend build: $([ $rc -eq 0 ] && echo ok || echo "FAILED (see $OUT/frontend-build.log)")"

echo "## 3/3 browser E2E (Playwright + Chrome) on a fresh test stack"
"$ROOT/scripts/stop.sh" test >/dev/null 2>&1
rm -rf "$ROOT/var/test"
export RATE_LIMIT_PER_MIN=600 SPEECH_RATE_LIMIT_PER_MIN=120
if "$ROOT/scripts/start.sh" test >"$OUT/e2e-stack.log" 2>&1; then
  ( cd "$ROOT/frontend" && E2E_BASE_URL=http://127.0.0.1:${TEST_WEB_PORT:-6123} npx playwright test ) | tee "$OUT/e2e.log"
  rc=${PIPESTATUS[0]}; [ $rc -ne 0 ] && FAILED=1
  cp -f "$ROOT/frontend/test-results/e2e-results.json" "$OUT/" 2>/dev/null
  note "e2e: $(grep -E '^\s+[0-9]+ (passed|failed|skipped|flaky)' "$OUT/e2e.log" | tr -s ' ' | tr '\n' ' ')"
else
  FAILED=1; note "e2e: BLOCKED — test stack did not start (see $OUT/e2e-stack.log)"
fi
"$ROOT/scripts/stop.sh" test >/dev/null 2>&1
[ "${KEEP_TEST_VAR:-0}" = "1" ] || rm -rf "$ROOT/var/test"

echo; echo "################ summary"; printf '%s\n' "${SUMMARY[@]}"; echo "reports: $OUT"
exit $FAILED
