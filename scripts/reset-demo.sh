#!/usr/bin/env bash
# Reset demo data of the chosen environment: removes demo sessions, conversations, transcripts, judge runs, materials
# and cached audio files. The knowledge base is re-seeded from backend/data. Nothing else is touched.
set -euo pipefail
source "$(dirname "$0")/_env.sh" "${1:-dev}"
cd "$ROOT/backend"
"$PY" -m app.manage reset-demo
