#!/usr/bin/env bash
# Dual-path evaluation: benchmark 20 + blind sets 1-4, each under the rule path and the model path (engine saig).
# Every set is frozen (questions only, real answers) before any answer key is opened; scoring runs afterwards.
# Usage: scripts/eval_dual.sh <tag>   (e.g. r2)  — needs the dev stack (8123) running; the model path makes paid calls to
# the configured model service (LLM_PROVIDER). ENGINES="saig" runs one path only.
# The five sets of one path run at the same time. Start the dev stack with room for that, or the app's own per-minute caps
# turn some answers into rule fallbacks (the count is printed at the end; it must be 0 for a valid model run):
#   SAIG_RATE_LIMIT_PER_MIN=400 SAIG_MAX_CONCURRENCY=10 RATE_LIMIT_PER_MIN=600 scripts/start.sh dev
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:?tag}"
PY=backend/.venv/bin/python
API="${API:-http://127.0.0.1:8123}"
ENGINES="${ENGINES:-rule saig}"
WORKERS="${WORKERS:-2}"
declare -a SETS=("blind:evidence/blind" "blind2:evidence/blind2" "blind3:evidence/blind3" "blind4:evidence/blind4")
for ENGINE in $ENGINES; do
  echo "== freeze benchmark + ${#SETS[@]} blind sets ($ENGINE)"
  declare -a PIDS=()
  $PY scripts/export_benchmark.py --api "$API" --engine "$ENGINE" --out evidence/benchmark --name "$TAG-$ENGINE-benchmark-report" > "var/eval-$TAG-benchmark-$ENGINE.log" 2>&1 &
  PIDS+=($!)
  for S in "${SETS[@]}"; do
    SET="${S%%:*}"; OUT="${S#*:}"
    $PY scripts/run_blind.py --api "$API" --engine "$ENGINE" --workers "$WORKERS" --questions "tests/$SET/blind-questions.csv" --out "$OUT" --name "$TAG-$ENGINE" > "var/eval-$TAG-$SET-$ENGINE.log" 2>&1 &
    PIDS+=($!)
  done
  RC=0; for P in "${PIDS[@]}"; do wait "$P" || RC=1; done
  tail -n 2 "var/eval-$TAG-benchmark-$ENGINE.log"
  for S in "${SETS[@]}"; do tail -n 1 "var/eval-$TAG-${S%%:*}-$ENGINE.log"; done
  [ "$RC" = 0 ] || { echo "a set failed; see var/eval-$TAG-*-$ENGINE.log" >&2; exit 1; }
done
echo "== all frozen; scoring now"
for ENGINE in $ENGINES; do
  for S in "${SETS[@]}"; do
    SET="${S%%:*}"; OUT="${S#*:}"
    echo "== score $SET ($ENGINE)"
    $PY scripts/score_blind.py --frozen "$OUT/$TAG-$ENGINE-frozen.json" --key "tests/$SET/blind-key.csv" --name "$TAG-$ENGINE-report" | sed -n 5,9p
  done
  FALLBACKS=$(cat var/eval-"$TAG"-blind*-"$ENGINE".log | grep -c "rule_fallback" || true)
  echo "== $ENGINE: blind answers that fell back to the rule path: $FALLBACKS"
done
