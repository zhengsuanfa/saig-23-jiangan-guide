#!/usr/bin/env bash
# Checks against REAL external things (kept out of test-all.sh because they need the network / audio hardware):
#  1. re-fetch every cited source page and confirm each stored excerpt is still on it (writes var/test-reports/source-recheck.json)
#  2. paid providers (SAIG gateway / Volcengine TTS): only reported as configured / not configured — never called without
#     keys in .env, and this script never prints key values
# Real local ASR (faster-whisper) + TTS (macOS say) round trips already run inside test-all.sh (tests/test_speech.py).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/var/test-reports"; mkdir -p "$OUT"
cd "$ROOT"
echo "## 1/2 online source re-verification"
backend/.venv/bin/python scripts/verify_sources.py --out "$OUT/source-recheck.json"
rc=$?
echo "## 2/2 external provider configuration"
for v in SAIG_BASE_URL SAIG_API_KEY SAIG_MODEL VOLC_TTS_API_KEY VOLC_TTS_APP_ID; do
  val="$(grep -E "^$v=" .env 2>/dev/null | cut -d= -f2- | sed 's/ #.*//')"
  if [ -n "$val" ]; then echo "$v: set"; else echo "$v: not configured"; fi
done
echo "paid providers are not called by this project unless the variables above are set and authorised (see README)."
exit $rc
