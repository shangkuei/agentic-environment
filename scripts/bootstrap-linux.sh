#!/usr/bin/env bash
# Bootstrap a non-NixOS Linux user: install pinned Nix if missing, then switch the standalone
# Home Manager configuration. Run it in your own terminal; sudo prompts come from the installer.
set -euo pipefail
ENV_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
NIX_DAEMON_PROFILE=/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
# Existing files Home Manager takes over are renamed with this suffix instead of failing the switch.
BACKUP_SUFFIX=before-home-manager

[[ "$(uname -s)" == Linux ]] || { printf 'Linux only; use scripts/bootstrap-macos.sh on macOS.\n' >&2; exit 2; }
case "$(uname -m)" in
  x86_64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=aarch64 ;;
  *) printf 'Unsupported architecture: %s\n' "$(uname -m)" >&2; exit 2 ;;
esac
# Usage: scripts/bootstrap-linux.sh [host]; the host file is created for this user if missing.
HOST=${1:-linux}
HOST_FILE="$ENV_ROOT/hosts/$HOST.nix"
if [[ ! -f "$HOST_FILE" ]]; then
  python3 -B "$ENV_ROOT/scripts/new-host.py" "$HOST" && git -C "$ENV_ROOT" add "hosts/$HOST.nix"
fi
EXPECTED_HOME=$(sed -n 's/.*homeDirectory = "\([^"]*\)".*/\1/p' "$HOST_FILE")
[[ "$HOME" == "$EXPECTED_HOME" ]] || {
  printf 'hosts/%s.nix expects home %s, but this user has %s. Edit it or pass another host name.\n' "$HOST" "$EXPECTED_HOME" "$HOME" >&2
  exit 2
}
CONFIG="$HOST-$ARCH"

if [[ ! -x /nix/var/nix/profiles/default/bin/nix ]]; then
  printf '==> Installing pinned Nix (checksum verified); the installer shows its plan first.\n'
  INSTALLER=$(python3 "$ENV_ROOT/scripts/bootstrap-user.py" nix-installer)
  sudo "$INSTALLER" install --enable-flakes --explain
fi
# shellcheck disable=SC1090
[[ -r "$NIX_DAEMON_PROFILE" ]] && . "$NIX_DAEMON_PROFILE"

printf '==> Building %s\n' "$CONFIG"
cd "$ENV_ROOT"
nix build ".#homeConfigurations.\"$CONFIG\".activationPackage" --out-link "result-$CONFIG"
printf '==> Activating; replaced files keep a .%s copy\n' "$BACKUP_SUFFIX"
HOME_MANAGER_BACKUP_EXT=$BACKUP_SUFFIX "./result-$CONFIG/activate"

ZSH_PATH="$HOME/.nix-profile/bin/zsh"
if [[ "$(getent passwd "$USER" | cut -d: -f7)" != "$ZSH_PATH" ]]; then
  printf '\nTo make zsh your login shell:\n  echo %s | sudo tee -a /etc/shells && chsh -s %s\n' "$ZSH_PATH" "$ZSH_PATH"
fi
printf 'Done. Open a new terminal. chezmoi still writes zsh files on Linux until this host is listed in its handover.\n'
