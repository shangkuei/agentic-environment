#!/usr/bin/env bash
# Download the resident SSH keys from a plugged-in YubiKey (FIDO2) into ~/.ssh with ssh-keygen -K.
# Homebrew's OpenSSH has the FIDO support macOS's ssh-keygen lacks. ssh-keygen asks for the PIN,
# a touch, and before replacing a key file that already exists.
set -euo pipefail
KEYGEN=ssh-keygen
[[ -x /opt/homebrew/bin/ssh-keygen ]] && KEYGEN=/opt/homebrew/bin/ssh-keygen
mkdir -p -m 700 "$HOME/.ssh"
cd "$HOME/.ssh"
"$KEYGEN" -K
printf 'Keys are in ~/.ssh. List the ones to load in SSH_AGENT_KEYS (config/local.env or the vault item ssh/<profile>).\n'
