set positional-arguments

# List the available commands.
default:
    @just --list

# Run the repository's offline regression tests.
test:
    python3 -B -m unittest discover -s scripts -p 'test_*.py'
    python3 -B scripts/planning-service-render.test.py

# Read installed versions and compare them with the declared baseline.
versions:
    @python3 -B scripts/check-mac.py --versions-only

# Check for stable upstream updates, or show the last weekly report with --last.
check-updates *args:
    @python3 -B scripts/check-updates.py "$@"

# Build a Nix system for laptop or mac-studio without activating it.
build profile="laptop":
    scripts/nix-build.sh "$1"

# Review the specified built system and current activation targets.
review profile="laptop" *args:
    python3 -B scripts/review-nix-activation.py "$@"

# Check the current Mac's tools and Nix daemon.
check-mac *args:
    python3 -B scripts/check-mac.py "$@"

# Check declared desktop preferences against the current Mac.
check-desktop *args:
    python3 -B scripts/check-desktop.py "$@"

# Check login shell command resolution.
check-shell *args:
    python3 -B scripts/check-shell-path.py "$@"

# Inspect the signed Herdr App/Core baseline and selected program config.
inspect-herdr:
    python3 -B scripts/herdr-baseline.py inspect --manifest config/herdr/baseline.json --programs config/herdr-app/programs.json

# Bootstrap the pinned legacy Herdr TUI for the workbench workflow.
bootstrap-herdr-tui:
    python3 -B scripts/bootstrap-user.py herdr

# Launch the separate legacy Ghostty/Herdr workbench.
workbench *args:
    scripts/launch-ghostty.sh "$@"

# Render headless planning service definitions for review.
render-planning-service *args:
    python3 -B scripts/planning-service-render.py "$@"

# Install the planning CLI from its source checkout.
install-planning-cli checkout:
    scripts/install-planning-cli.sh "$1"

# Review agent instruction, settings and hook file differences before a switch.
agents-review:
    python3 -B scripts/agents-sync.py review

# Check that agent files match their sources and count hooks by installer.
check-agents:
    python3 -B scripts/agents-sync.py check
