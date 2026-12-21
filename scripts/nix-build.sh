#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
HOST_PROFILE=${1:-${AGENTIC_ENVIRONMENT_PROFILE:-}}
[[ -n "$HOST_PROFILE" ]] || { printf 'Name the profile: hosts/<profile>.nix (no AGENTIC_ENVIRONMENT_PROFILE yet).\n' >&2; exit 2; }
[[ -f "$ENV_ROOT/hosts/$HOST_PROFILE.nix" ]] || {
  printf 'No hosts/%s.nix. Create it with: scripts/new-host.py %s\n' "$HOST_PROFILE" "$HOST_PROFILE" >&2; exit 2; }
if ! command -v nix >/dev/null 2>&1 && [[ -r /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ]]; then
  . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
fi
command -v nix >/dev/null 2>&1 || { printf 'Nix is not installed. Run scripts/bootstrap-macos.sh in your terminal.\n' >&2; exit 127; }
cd "$ENV_ROOT"
NIX=(nix --extra-experimental-features 'nix-command flakes')
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
step "[1/2] Locking flake inputs"
# Generate the real lock file with Nix; never synthesize narHash values by hand.
"${NIX[@]}" flake lock
step "[2/2] Building $HOST_PROFILE ($(git rev-parse --short HEAD)$(git diff --quiet || echo ', dirty'))"
TARGET=".#darwinConfigurations.$HOST_PROFILE.system"
if command -v nom >/dev/null 2>&1; then
  # nix-output-monitor draws a live tree of downloads and builds.
  "${NIX[@]}" build "$TARGET" --out-link "result-$HOST_PROFILE" --log-format internal-json -v 2>&1 | nom --json
else
  "${NIX[@]}" build "$TARGET" --out-link "result-$HOST_PROFILE" --print-build-logs
fi
printf 'Built %s: %s\nReview it with: just review %s\n' "$HOST_PROFILE" "$(readlink "result-$HOST_PROFILE")" "$HOST_PROFILE"
