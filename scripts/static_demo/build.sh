#!/usr/bin/env bash
# Build the backend-less online demo into var/static-demo/dist (gitignored), then check what would be uploaded.
#   scripts/static_demo/build.sh            export snapshots from the local dev backend (8123), build, check
#   SKIP_EXPORT=1 scripts/static_demo/build.sh   rebuild with the snapshots already in var/static-demo/demo
# The default build (npm run build) and test-all are unchanged: only VITE_STATIC_DEMO=1 turns the static transport on.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
[ -d "$HOME/.local/node/bin" ] && export PATH="$HOME/.local/node/bin:$PATH"
OUT="$ROOT/var/static-demo"
DIST="$OUT/dist"
if [ "${SKIP_EXPORT:-0}" != "1" ]; then node "$ROOT/scripts/static_demo/export.mjs" --out "$OUT/demo" "$@"; fi
[ -f "$OUT/demo/index.json" ] || { echo "no snapshots in $OUT/demo: run without SKIP_EXPORT first" >&2; exit 2; }
( cd "$ROOT/frontend" && VITE_STATIC_DEMO=1 npx vite build --outDir "$DIST" --emptyOutDir --logLevel warn )
cp -R "$OUT/demo" "$DIST/demo"
cp "$ROOT/scripts/static_demo/netlify.toml" "$OUT/netlify.toml"
printf '/*    /index.html   200\n' > "$DIST/_redirects"
printf '/*\n  X-Content-Type-Options: nosniff\n  X-Frame-Options: DENY\n  Referrer-Policy: strict-origin-when-cross-origin\n  Permissions-Policy: microphone=(), camera=(), geolocation=()\n' > "$DIST/_headers"

echo "== checks on $DIST (counts only, no values printed)"
set +x
fail=0
# 1) every non-empty value (at least 8 characters) in this project's .env is matched against every uploaded file;
#    only variable names and counts are printed. Secret-class variables (KEY/TOKEN/SECRET/PASSWORD) and URL values must
#    match nothing; other values are public configuration the UI shows on purpose (model name, environment, engine).
if [ -f "$ROOT/.env" ]; then
  while IFS= read -r line; do
    name="${line%%=*}"
    val="$(printf '%s' "${line#*=}" | sed -e 's/[[:space:]]*#.*$//' -e 's/^["'"'"']//' -e 's/["'"'"']$//')"
    [ "${#val}" -ge 8 ] || continue
    c=$( (grep -rlF -- "$val" "$DIST" || true) | wc -l | tr -d ' ')
    if printf '%s' "$name" | grep -qE 'KEY|TOKEN|SECRET|PASSWORD|PRIVATE' || printf '%s' "$val" | grep -qE '^https?://'; then
      echo "secret/url  $name: files $c"; [ "$c" = "0" ] || fail=1
    else
      echo "public cfg  $name: files $c"
    fi
  done < <(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$ROOT/.env")
fi
# 2) no local API address, no model gateway, no local paths or e-mail addresses
for pat in '127\.0\.0\.1' 'localhost:' 'llm\.markyin\.com' '/Users/' '/var/folders/' '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(com|cn|net|org|io)'; do
  c=$( (grep -rlE "$pat" "$DIST" || true) | wc -l | tr -d ' ')
  echo "files matching $pat: $c"
  [ "$c" = "0" ] || fail=1
done
# 2b) archives are opened and their contents scanned the same way (patterns and secret-class values)
for z in $(find "$DIST" -name '*.zip'); do
  zc=$( (unzip -p "$z" | grep -cE '127\.0\.0\.1|localhost:|llm\.markyin\.com|/Users/|/var/folders/' || true) )
  zs=0
  if [ -f "$ROOT/.env" ]; then
    sv="$(grep -E '^[A-Za-z_][A-Za-z0-9_]*(KEY|TOKEN|SECRET|PASSWORD|PRIVATE)[A-Za-z0-9_]*=' "$ROOT/.env" | cut -d= -f2- | sed -e 's/[[:space:]]*#.*$//' -e 's/^["'"'"']//' -e 's/["'"'"']$//' | awk 'length>=8')"
    [ -n "$sv" ] && zs=$( (unzip -p "$z" | grep -cF -f <(printf '%s\n' "$sv") || true) )
  fi
  echo "inside $(basename "$z"): local/gateway lines $zc, secret values $zs"
  [ "$zc" = "0" ] && [ "$zs" = "0" ] || fail=1
done
# 3) no source maps, size under 50 MB
sm=$(find "$DIST" -name '*.map' | wc -l | tr -d ' '); echo "source maps: $sm"; [ "$sm" = "0" ] || fail=1
kb=$(du -sk "$DIST" | cut -f1); echo "size: $((kb / 1024)) MB ($(find "$DIST" -type f | wc -l | tr -d ' ') files)"
[ "$kb" -lt 51200 ] || fail=1
[ "$fail" = "0" ] && echo "OK: $DIST is ready to upload" || { echo "CHECK FAILED: do not upload" >&2; exit 1; }
