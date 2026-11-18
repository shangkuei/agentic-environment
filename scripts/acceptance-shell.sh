#!/usr/bin/env bash
set -uo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ENV_ROOT/scripts/run-fixture-acceptance.py"
printf '\nValidation result is in %s/task-result.json\n' "$AGENTIC_ENVIRONMENT_RUN_DIR"
exec /bin/zsh -l
