# Agentic Environment

Executable configuration, bootstrap procedures, and checks for the personal agentic environment. Approved intent and acceptance criteria live in the sibling [context repository](../agentic-environment-context/README.md); the active planning tracker owns dynamic progress.

## Started macOS slice

This repository now contains pinned nix-darwin/Home Manager source, laptop and intended Mac Studio profiles, a checksum-verified Herdr TUI bootstrap, new separate-launch Ghostty/Herdr configuration, and an isolated representative Codex task. Mac work proceeds in parallel with the Sites planning service.

The user-level Herdr/Ghostty slice has started. Nix is not installed: the Mac requires a human administrator password. Nix evaluation, lock generation, build, system activation, desktop/system preference selection, and second-Mac reproduction remain pending. A successful isolated agent task is one supporting workflow result, not phase 1 completion.

## Run the prepared workflow

From this checkout:

```sh
python3 scripts/bootstrap-user.py herdr
python3 scripts/check-mac.py --bootstrap-only
scripts/launch-ghostty.sh
```

The launcher opens a separate Ghostty process with default config loading disabled, using the new versioned profile and a fresh named Herdr session. It does not replace the chezmoi-owned daily Ghostty config. Herdr runtime copies and receipts live in ignored `.runs/`; bootstrap binaries live in ignored `.bootstrap/`. The wrapper prefers an eventual managed `herdr` on PATH and otherwise uses the pinned bootstrap binary.

For the representative real-agent task:

```sh
scripts/launch-ghostty.sh --acceptance
```

A fresh isolated Git fixture is copied from `fixtures/title-normalization`. Inside a real Herdr pane, Codex implements the requested function, then five pre-existing checks run again. The runner records baseline/final exit codes and verifies that the test file is unchanged. It refuses direct execution outside Herdr. Each named run has one task receipt and then leaves an ordinary shell available; reopening the same completed run does not rerun the agent task.

## Human administrator step

Run the prepared [Nix wizard](scripts/bootstrap-nix-macos.sh) in your own terminal:

```sh
scripts/bootstrap-nix-macos.sh
```

Its three stages are: review the fixed installer and scope; enter the password directly into `sudo` and review the official installer's plan; verify the Nix executable. No password is captured by this repository or an agent. The installer is pinned to NixOS/nix-installer 2.35.4 with a checked release digest. It creates the Nix store, build users, and daemon service and retains its uninstall receipt; user-profile modification is disabled. It does not activate this repository's system configuration.

Once that human step is complete:

```sh
scripts/nix-build.sh laptop
```

The build script generates the real `flake.lock` with Nix and builds the selected system without switching it. Review the build and settings before privileged activation. The Mac Studio declaration is an intended profile; verify its actual username, home, OS, access, and host-specific settings before using it there. Do not increase state versions casually after first activation.

## Configuration ownership

- nix-darwin: Nix/system layer and explicitly chosen desktop/system values.
- Home Manager: initial user packages and dedicated validation config targets.
- Existing chezmoi/user sources: current shell, default Ghostty, Hammerspoon, Homebrew, VS Code, and agent credentials until explicit setting-by-setting handover.

See the [ownership map](docs/configuration-ownership.md), [verified bootstrap sources](docs/bootstrap-sources.md), and [first-run evidence summary](docs/macos-start-evidence.md). Source/schema decisions remain in the [context](../agentic-environment-context/docs/context.md), [Mac spec](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md), and [validation criteria](../agentic-environment-context/docs/validation/phase-1.md). Executable planning-tool installation belongs here once its owning planning repository publishes a usable CLI; that workstream is being handled separately.
