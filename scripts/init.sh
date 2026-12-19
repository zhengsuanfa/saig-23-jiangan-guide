#!/usr/bin/env bash
# One-time setup from a fresh clone: Python venv + locked deps, frontend deps, ASR model, DB migration + knowledge seed.
set -euo pipefail
source "$(dirname "$0")/_env.sh" "${1:-dev}"
cd "$ROOT"
[ -f .env ] || cp .env.example .env
if [ ! -x "$PY" ]; then python3 -m venv backend/.venv; fi
"$PY" -m pip install -q --upgrade pip
"$PY" -m pip install -q -r backend/requirements.lock
(cd frontend && npm ci --no-audit --no-fund)
if [ ! -f backend/models/faster-whisper-small/model.bin ]; then "$PY" scripts/download_asr_model.py; fi
(cd backend && "$PY" -m app.manage init)
echo "init done ($MODE): database $VAR_DIR/app.sqlite"
