#!/usr/bin/env bash
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
HOST_PROFILE=${1:-laptop}
case "$HOST_PROFILE" in laptop|mac-studio) ;; *) printf 'Use laptop or mac-studio.\n' >&2; exit 2 ;; esac
if ! command -v nix >/dev/null 2>&1 && [[ -r /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ]]; then
  . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
fi
command -v nix >/dev/null 2>&1 || { printf 'Nix is not installed. Run scripts/bootstrap-nix-macos.sh in your terminal.\n' >&2; exit 127; }
cd "$ENV_ROOT"
# Generate the real lock file with Nix; never synthesize narHash values by hand.
nix --extra-experimental-features 'nix-command flakes' flake lock
nix --extra-experimental-features 'nix-command flakes' build ".#darwinConfigurations.$HOST_PROFILE.system" --out-link "result-$HOST_PROFILE"
printf 'Built %s. Review the result before any sudo activation.\n' "$HOST_PROFILE"
