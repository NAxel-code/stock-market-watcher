#!/usr/bin/env bash
# CI #41 phase 4: server-only secrets must never reach the browser.
# 1. No NEXT_PUBLIC_ variable may carry a secret-sounding name (NEXT_PUBLIC_ values are inlined into the client bundle).
# 2. The built client bundle (.next/static) must not name a server-only variable or contain a key-shaped string.
# Usage: scripts/check_client_secrets.sh [frontend-dir]   (run after `next build`)
set -euo pipefail

FRONTEND="${1:-frontend}"
STATIC="$FRONTEND/.next/static"
SERVER_ONLY='SUPABASE_SERVICE_ROLE_KEY|JWT_SECRET_KEY|ADMIN_PASSWORD|ADMIN_TOTP_SECRET|ADMIN_EMAIL|SEC_USER_AGENT|VERCEL_AUTOMATION_BYPASS_SECRET'
KEY_SHAPES='(^|[^A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}|(^|[^A-Za-z0-9_])sk_live_[A-Za-z0-9]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
fail=0

bad_public=$(grep -rhoE 'NEXT_PUBLIC_[A-Z0-9_]+' "$FRONTEND/src" | sort -u | grep -E 'SECRET|SERVICE_ROLE|PASSWORD|TOTP|PRIVATE|TOKEN' || true)
if [ -n "$bad_public" ]; then
  echo "::error::Secret-sounding NEXT_PUBLIC_ variables (their values ship to every browser): $bad_public"
  fail=1
fi

if [ ! -d "$STATIC" ]; then
  echo "::error::$STATIC not found; run next build first"
  exit 1
fi

named=$(grep -rlE "$SERVER_ONLY" "$STATIC" || true)
if [ -n "$named" ]; then
  echo "::error::Client bundle names a server-only variable:"; echo "$named"
  fail=1
fi

shaped=$(grep -rlE "$KEY_SHAPES" "$STATIC" || true)
if [ -n "$shaped" ]; then
  echo "::error::Client bundle contains a key-shaped string:"; echo "$shaped"
  fail=1
fi

[ "$fail" -eq 0 ] && echo "Client bundle check passed: no server-only names or key-shaped strings in $STATIC"
exit "$fail"
