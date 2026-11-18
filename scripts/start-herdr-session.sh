#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ENV_ROOT/scripts/herdr.sh" --session "$AGENTIC_ENVIRONMENT_SESSION"
