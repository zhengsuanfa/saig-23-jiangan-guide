#!/usr/bin/env bash
# Stop only the processes this project started (by pid file).
set -uo pipefail
source "$(dirname "$0")/_env.sh" "${1:-dev}"
for name in web worker api; do
  if alive "$name"; then
    pid="$(cat "$RUN_DIR/$name.pid")"
    kill "$pid" 2>/dev/null
    for i in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done
    kill -0 "$pid" 2>/dev/null && kill -9 "$pid" 2>/dev/null
    echo "$name stopped (pid $pid)"
  fi
  rm -f "$RUN_DIR/$name.pid"
done
