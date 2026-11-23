#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
exec python3 "$ENV_ROOT/scripts/ghostty-workbench.py" "$@"
