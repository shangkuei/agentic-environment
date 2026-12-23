set positional-arguments

# List the available commands.
default:
    @just --list

# Run the repository's offline regression tests.
test:
    python3 -B -m unittest discover -s scripts -p 'test_*.py'

# Read installed versions and compare them with the declared baseline.
versions:
    @python3 -B scripts/check-mac.py --versions-only

# Check for stable upstream updates, or show the last weekly report with --last.
check-updates *args:
    @python3 -B scripts/check-updates.py "$@"

# Move Nix inputs to their release branch heads, build, and list package changes.
update profile=env_var_or_default("AGENTIC_ENVIRONMENT_PROFILE", ""):
    python3 -B scripts/update-inputs.py
    scripts/nix-build.sh "$1"
    nix store diff-closures /run/current-system "./result-$1"
    @echo "Commit flake.nix, flake.lock and tools/versions.json, then run just review $1."

# Build the macOS system for hosts/<profile>.nix (default: this Mac's profile) without activating it.
build profile=env_var_or_default("AGENTIC_ENVIRONMENT_PROFILE", ""):
    scripts/nix-build.sh "$1"

# Review the specified built system and current activation targets.
review profile=env_var_or_default("AGENTIC_ENVIRONMENT_PROFILE", "") *args:
    python3 -B scripts/review-nix-activation.py "$@"

# Activate the latest reviewed system with sudo, after re-verifying its receipt.
activate profile=env_var_or_default("AGENTIC_ENVIRONMENT_PROFILE", ""):
    python3 -B scripts/activate.py "$1"

# Check the current Mac's tools and Nix daemon.
check-mac *args:
    python3 -B scripts/check-mac.py "$@"

# Check declared desktop preferences against the current Mac.
check-desktop *args:
    python3 -B scripts/check-desktop.py "$@"

# Check login shell command resolution.
check-shell *args:
    python3 -B scripts/check-shell-path.py "$@"

# Install the planning CLI from its source checkout.
install-planning-cli checkout:
    scripts/install-planning-cli.sh "$1"

# Write Git identity and SSH settings now from Vaultwarden (rbw unlocked) or config/local.env; --ask prompts for each value.
local-settings *args:
    python3 -B scripts/local-settings.py --env "${AGENTIC_ENVIRONMENT_CHECKOUT:-.}/config/local.env" --rbw "$(command -v rbw)" {{args}}

# Back up config/agents/local/ to this host's Vaultwarden item (needs BW_SESSION from bw unlock).
agents-backup host:
    python3 -B scripts/agents-local.py backup {{host}}

# Restore config/agents/local/ from a host's Vaultwarden item; --force replaces changed files.
agents-restore host *args:
    python3 -B scripts/agents-local.py restore {{host}} {{args}}

# Download resident SSH keys from a plugged-in YubiKey into ~/.ssh (ssh-keygen -K).
yubikey-keys:
    scripts/yubikey-keys.sh

# Mount SMB_MOUNTS from config/local.env with the Vaultwarden login smb (rbw unlocked).
mount:
    python3 -B scripts/smb-mount.py

# Check that Rex and Orca know the machines in REMOTE_HOSTS in config/local.env.
check-remote-hosts:
    python3 -B scripts/remote-hosts.py check

# Add missing REMOTE_HOSTS machines to Rex and show how to pair the ones missing in Orca.
remote-hosts:
    python3 -B scripts/remote-hosts.py add

# Review Orca preference differences: import Orca's value, or keep the repo's and set it in Orca.
orca-review:
    python3 -B scripts/orca-settings.py review

# Check that Orca's preferences match config/orca/<profile>.json.
check-orca:
    python3 -B scripts/orca-settings.py check

# Replace config/orca/<profile>.json with all of Orca's current preferences.
orca-snapshot:
    python3 -B scripts/orca-settings.py snapshot

# Review agent instruction, settings and hook file differences before a switch.
agents-review:
    python3 -B scripts/agents-sync.py review --env "${AGENTIC_ENVIRONMENT_CHECKOUT:-.}/config/local.env"

# Check that agent files match their sources and count hooks by installer.
check-agents:
    python3 -B scripts/agents-sync.py check --env "${AGENTIC_ENVIRONMENT_CHECKOUT:-.}/config/local.env"

# Write hosts/<name>.nix for this machine's user, home and architecture.
new-host name:
    python3 -B scripts/new-host.py {{name}}
