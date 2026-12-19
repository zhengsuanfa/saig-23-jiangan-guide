# shared helpers for the run scripts (sourced, not executed)
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-dev}"
case "$MODE" in
  dev)  export APP_ENV=development API_PORT=8123 WEB_PORT=5123 ;;
  test) export APP_ENV=test API_PORT="${TEST_API_PORT:-9123}" WEB_PORT="${TEST_WEB_PORT:-6123}" ;;   # override only to avoid a busy port
  *) echo "usage: $0 [dev|test]" >&2; exit 2 ;;
esac
export VAR_DIR="$ROOT/var/$MODE"
RUN_DIR="$VAR_DIR/run"
mkdir -p "$RUN_DIR"
if [ -d "$HOME/.local/node/bin" ]; then export PATH="$HOME/.local/node/bin:$PATH"; fi
PY="$ROOT/backend/.venv/bin/python"
# SAIG key fallback (dev only): when neither the environment nor .env has it, try the login keychain item named by
# SAIG_KEYCHAIN_SERVICE / SAIG_KEYCHAIN_ACCOUNT (both must be set; nothing is assumed) quietly; failure simply means
# "not configured". The value is never echoed (xtrace off) and this never creates a keychain item.
if [ "$MODE" = dev ] && [ -z "${SAIG_API_KEY:-}" ] && ! grep -qE '^SAIG_API_KEY=.+' "$ROOT/.env" 2>/dev/null && command -v security >/dev/null; then
  { set +x; } 2>/dev/null
  _k=""
  if [ -n "${SAIG_KEYCHAIN_SERVICE:-}" ] && [ -n "${SAIG_KEYCHAIN_ACCOUNT:-}" ]; then
    _k="$(security find-generic-password -s "$SAIG_KEYCHAIN_SERVICE" -a "$SAIG_KEYCHAIN_ACCOUNT" -w 2>/dev/null || true)"
  fi
  if [ -n "$_k" ]; then export SAIG_API_KEY="$_k"; fi
  unset _k
fi
alive() { [ -f "$RUN_DIR/$1.pid" ] && kill -0 "$(cat "$RUN_DIR/$1.pid")" 2>/dev/null; }
