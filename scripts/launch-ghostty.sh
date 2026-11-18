#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
GHOSTTY_APP=/Applications/Ghostty.app
[[ -d "$GHOSTTY_APP" ]] || { printf 'Ghostty.app is required.\n' >&2; exit 127; }
MODE=${1:-workbench}
case "$MODE" in workbench|--acceptance) ;; *) printf 'Use workbench or --acceptance.\n' >&2; exit 2 ;; esac
RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
export AGENTIC_ENVIRONMENT_RUN_DIR="$ENV_ROOT/.runs/$RUN_ID"
export AGENTIC_ENVIRONMENT_SESSION="agentic-mac-$(date -u +%H%M%S)"
mkdir -p "$AGENTIC_ENVIRONMENT_RUN_DIR"
export HERDR_CONFIG_PATH="$AGENTIC_ENVIRONMENT_RUN_DIR/herdr.toml"
cp "$ENV_ROOT/config/herdr/validation.toml" "$HERDR_CONFIG_PATH"
if [[ "$MODE" == --acceptance ]]; then
  python3 - "$HERDR_CONFIG_PATH" "$ENV_ROOT/scripts/acceptance-shell.sh" <<'PYTHON'
from pathlib import Path
import sys
p=Path(sys.argv[1]);p.write_text(p.read_text().replace('default_shell = "/bin/zsh"', 'default_shell = "'+sys.argv[2]+'"'))
PYTHON
fi
printf '%s\n' "$AGENTIC_ENVIRONMENT_RUN_DIR" > "$ENV_ROOT/.runs/latest"
python3 - "$ENV_ROOT" "$AGENTIC_ENVIRONMENT_RUN_DIR" "$AGENTIC_ENVIRONMENT_SESSION" "$MODE" <<'PYTHON'
from pathlib import Path
import hashlib,json,sys
root,run,session,mode=sys.argv[1:]
config=Path(root)/"config/ghostty/validation.conf"
(Path(run)/"launch.json").write_text(json.dumps({"session":session,"mode":mode,"config":str(config),"configSha256":hashlib.sha256(config.read_bytes()).hexdigest(),"defaultConfigFiles":False,"newGhosttyInstance":True},indent=2)+"\n")
PYTHON

# `open -n` creates a separate GUI process; default config loading is disabled.
OPEN_ARGS=(-na "$GHOSTTY_APP")
if [[ "${AGENTIC_ENVIRONMENT_BACKGROUND:-0}" == 1 ]]; then OPEN_ARGS=(-gna "$GHOSTTY_APP"); fi
open "${OPEN_ARGS[@]}" --env "HERDR_CONFIG_PATH=$HERDR_CONFIG_PATH" --env "AGENTIC_ENVIRONMENT_RUN_DIR=$AGENTIC_ENVIRONMENT_RUN_DIR" --env "AGENTIC_ENVIRONMENT_SESSION=$AGENTIC_ENVIRONMENT_SESSION" --args --config-default-files=false --config-file="$ENV_ROOT/config/ghostty/validation.conf" --working-directory="$ENV_ROOT" -e "$ENV_ROOT/scripts/start-herdr-session.sh"
printf 'Opened a separate Ghostty validation session. Run directory: %s\n' "$AGENTIC_ENVIRONMENT_RUN_DIR"
