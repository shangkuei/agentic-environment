#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
if command -v herdr >/dev/null 2>&1; then
  exec herdr "$@"
fi
HERDR_BINARY="$ENV_ROOT/.bootstrap/herdr/0.9.5/bin/herdr"
[[ -x "$HERDR_BINARY" ]] || { printf 'Run python3 %s/scripts/bootstrap-user.py herdr first.\n' "$ENV_ROOT" >&2; exit 1; }
exec "$HERDR_BINARY" "$@"
