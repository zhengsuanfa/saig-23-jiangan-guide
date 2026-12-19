#!/usr/bin/env bash
# Start API + worker + web for dev (8123/5123) or test (9123/6123). Logs and pids in var/<mode>/run/.
set -euo pipefail
source "$(dirname "$0")/_env.sh" "${1:-dev}"
launch() {
  local name="$1"; shift
  if alive "$name"; then echo "$name already running (pid $(cat "$RUN_DIR/$name.pid"))"; return; fi
  nohup "$@" >"$RUN_DIR/$name.log" 2>&1 &
  echo $! >"$RUN_DIR/$name.pid"
  echo "$name started (pid $!) log $RUN_DIR/$name.log"
}
cd "$ROOT/backend"
launch api "$ROOT/backend/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port "$API_PORT"
launch worker "$PY" -m app.worker
cd "$ROOT/frontend"
VITE_PORT="$WEB_PORT" API_PROXY="http://127.0.0.1:$API_PORT" launch web ./node_modules/.bin/vite --host 127.0.0.1 --port "$WEB_PORT" --strictPort
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$API_PORT/api/v1/health" >/dev/null 2>&1 && curl -fsS "http://127.0.0.1:$WEB_PORT/" >/dev/null 2>&1; then
    echo "ready: product http://127.0.0.1:$WEB_PORT/  judge http://127.0.0.1:$WEB_PORT/judge  api http://127.0.0.1:$API_PORT/api/v1/health"
    exit 0
  fi
  sleep 1
done
echo "services did not become ready in 60s; see $RUN_DIR/*.log" >&2
exit 1
