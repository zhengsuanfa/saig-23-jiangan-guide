#!/usr/bin/env bash
# Dual-path evaluation: benchmark 20 + blind sets 1-4, each under the rule path and the SAIG path.
# Every set is frozen (questions only, real answers) before any answer key is opened; scoring runs afterwards.
# Usage: scripts/eval_dual.sh <tag>   (e.g. r2)  — needs the dev stack (8123) running; SAIG path makes paid gateway calls.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:?tag}"
PY=backend/.venv/bin/python
API="${API:-http://127.0.0.1:8123}"
declare -a SETS=("blind:evidence/blind" "blind2:evidence/blind2" "blind3:evidence/blind3" "blind4:evidence/blind4")
for ENGINE in rule saig; do
  echo "== benchmark ($ENGINE)"
  $PY scripts/export_benchmark.py --api "$API" --engine "$ENGINE" --out evidence/benchmark --name "$TAG-$ENGINE-benchmark-report"
  for S in "${SETS[@]}"; do
    SET="${S%%:*}"; OUT="${S#*:}"
    echo "== freeze $SET ($ENGINE)"
    $PY scripts/run_blind.py --api "$API" --engine "$ENGINE" --questions "tests/$SET/blind-questions.csv" --out "$OUT" --name "$TAG-$ENGINE" > "var/eval-$TAG-$SET-$ENGINE.log"
    tail -1 "var/eval-$TAG-$SET-$ENGINE.log"
  done
done
echo "== all frozen; scoring now"
for ENGINE in rule saig; do
  for S in "${SETS[@]}"; do
    SET="${S%%:*}"; OUT="${S#*:}"
    echo "== score $SET ($ENGINE)"
    $PY scripts/score_blind.py --frozen "$OUT/$TAG-$ENGINE-frozen.json" --key "tests/$SET/blind-key.csv" --name "$TAG-$ENGINE-report" | sed -n 5,9p
  done
done
