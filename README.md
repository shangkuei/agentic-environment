# Agentic Environment

[繁體中文](README.zh.md)

Executable configuration, bootstrap procedures, and checks for the personal agentic environment. Approved intent and acceptance criteria live in the sibling [context repository](../agentic-environment-context/README.md); the active planning tracker owns dynamic progress.

## Everyday commands

With `just` on PATH, run `just` for the recipe list. Use `just test` for offline tests, `just versions` to compare the current Mac with repo pins, and `just build`, `just review` and `just activate` to build, review and switch this Mac's profile (`AGENTIC_ENVIRONMENT_PROFILE`, e.g. `shangkuei-air`; name it explicitly before the first activation); each prints its steps as it goes.

On pull request activity, GitHub Actions runs **PR tests / Offline tests** against the exact PR head. The hosted job runs `just test` in an unprivileged, network-isolated Linux container with a read-only checkout and disposable fixture storage. A new workflow can run on the PR that introduces it, but it does not backfill a check for existing pull requests. A later eligible event on an existing PR can start a run only if its resulting PR merge ref contains the workflow.

Run `just update` to move nixpkgs, nix-darwin and Home Manager to their release branch heads, build, and list package changes; commit, then `just review`. Run `just check-updates` for the upstream report and `just check-updates --last` for the last weekly result. On the configured Mac, the first interactive zsh after seven days starts the check in the background. A later shell shows a short notice when actionable findings change, and points to `just update` when a Nix input moved. Selected Homebrew tools query the public catalog directly; the wider Homebrew inventory uses the local catalog.

## Offline release preview

The [v1 release contract](docs/release-contract.md) previews candidate profiles and compares explicitly supplied versions without reading a machine or changing its configuration. It does not authorize activation or migrate daily files.

## Current tool direction

Orca is the agent workspace, with Claude Code, Codex and Antigravity CLI (`agy`) as the agents, Neovim as the terminal IDE and VS Code as the desktop IDE. Herdr App/Core, its TUI workbench, Ghostty, Rex and Infinitary were retired on 2026-12-21; their earlier evidence stays in Git history and the context repository.

## Agent configuration

[`config/agents/`](config/agents/README.md) holds the global instructions for every agent and lists each machine-wide instruction, settings and hook file. Home Manager links the engineering-skills agents and skills, and its activation writes those files as guarded copies. Run `just agents-review` before a switch to see each difference and decide to write, skip or import it. `just check-agents` reports the state.

Personal settings stay out of this public repository. Activation writes the Git identity (`~/.config/git/identity`), `allowed_signers`, `~/.ssh/config.local` and the ssh-agent key list from this profile's Vaultwarden items `git-identity/<profile>` and `ssh/<profile>` when `rbw` is unlocked, or from the ignored `config/local.env` (see `config/local.env.example`). The vault is optional: `config/local.env` alone works. Every vault item belongs to one profile and is named `<item>/<profile>` (for example `ssh/shangkuei-air`); profiles never share an item, though two may hold the same values. Secrets such as Zed's tokens come only from Vaultwarden, through `{{vault:item/field}}` placeholders in `config/agents`, read from `<item>/<profile>`. Run `just local-settings` to refresh without a switch, and `just yubikey-keys` to download resident SSH keys from a YubiKey. Activation, or `just mount` in between, mounts the SMB shares in `SMB_MOUNTS` with the Vaultwarden login `smb/<profile>`; problems are only warnings. The ignored agent files in `config/agents/local/` are backed up per host to Vaultwarden with `just agents-backup <host>` and restored with `just agents-restore <host>`. Orca's preferences are kept as a per-profile snapshot in `config/orca/`. Orca has no settings CLI, so activation only reports differences; `just orca-review` shows them as a diff and, for each one, imports Orca's value into the snapshot or tells you where to set the repo's value in Orca.

## Nix bootstrap and activation

Nix revision `2bb7097…` is active on this laptop after the initial, PATH and selected-desktop activations. The targeted user-shell repair has also completed. Do not rerun the installer or historical activation receipts. See the [actual shell compatibility record](docs/shell-path-compatibility.md). The reviewed shell-owner change is committed locally as `a434ab6…`, with unsigned local commits explicitly selected by the owner on 2026-11-23. Global signing configuration is unchanged. No sudo step is needed for that source repair. On a fresh host, install the Xcode Command Line Tools (`xcode-select --install`), clone this repository to `~/dev/shangkuei/agentic-environment`, and run the [macOS bootstrap](scripts/bootstrap-macos.sh) in your own terminal:

```sh
scripts/bootstrap-macos.sh shangkuei-air   # this MacBook Air; or mac-studio, or a new host name
```

It skips finished steps and walks through: Command Line Tools; Homebrew from its pinned, checksum-verified `Homebrew.pkg`; Nix from the pinned NixOS/nix-installer 2.35.4 (user-profile modification disabled); `just build` and `just review`; activation with your own `sudo`; then personal settings (YubiKey keys, Git identity, SSH). chezmoi is no longer used on macOS. When the ignored `config/agents/local/` is missing it offers to restore this profile's backup from Vaultwarden; otherwise activation skips those files. No password is captured by this repository or an agent.

Each `hosts/<name>.nix` is a profile: the flake builds every file there, so adding a machine or user needs no flake edit. For a name without a file, the bootstrap writes one from the current user, home and architecture with `scripts/new-host.py`; commit it in your fork. A host may set `checkout` and `skillsCheckout` when the repositories are not under `~/dev/shangkuei/`. The [new profile runbook](docs/new-profile.md) covers the whole setup, including vault items, Orca and checks, and which steps an agent may run.

On non-NixOS Linux, `scripts/bootstrap-linux.sh [host]` (default `linux`, built as `<host>-<arch>`) installs the same pinned Nix if missing and switches the standalone Home Manager configuration, keeping replaced files as `*.before-home-manager`.

The build script generates the real `flake.lock` with Nix and builds the selected system without switching it. Run `just review shangkuei-air` for a read-only inventory, then follow the [reviewed activation procedure](docs/nix-activation-plan.md). The initial module deliberately leaves Nix version/config/daemon management with the installer (`nix.enable = false`). The Mac Studio declaration is an intended profile; verify its actual username, home, OS, access, and host-specific settings before using it there. Do not increase state versions casually after first activation.

## Configuration ownership

- NixOS installer: installed Nix version, daemon/build users, and `/etc/nix/nix.conf`; no handover yet.
- nix-darwin: reviewed system layer and explicitly chosen desktop/system values.
- Home Manager: user packages, zsh, Git, SSH, Hammerspoon, editors (Neovim, Zed, VS Code formatters), engineering-skills agent and skill links, and the guarded agent instruction, settings and hook files.
- Homebrew: apps, fonts, `openssh` and `code-cli`; nix-darwin declares them without activation upgrades or cleanup. Orca keeps its own installer because it has no cask.
- chezmoi: nothing on macOS since 2026-12-21; it still serves Linux and Windows. Agent credentials stay with each app.

See the [selected desktop baseline and checks](docs/desktop-baseline.md), [ownership map](docs/configuration-ownership.md), [verified bootstrap sources](docs/bootstrap-sources.md), and [first-run evidence summary](docs/macos-start-evidence.md). Source/schema decisions remain in the [context](../agentic-environment-context/docs/context.md), [Mac spec](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md), and [validation criteria](../agentic-environment-context/docs/validation/phase-1.md). The planning tool now has a live Sites/D1 API and a dependency-light Node CLI in its separate source checkout. Install the user bootstrap command with:

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

The installer creates `~/.local/bin/agentic-plan` as a symlink to that checkout's executable `cli/plan.mjs`; it is idempotent for the same target and refuses unrelated files or links. It requires Node >=22.16, does not change PATH or shell files, and does not read or write a token. CLI service authorization stays in the macOS login Keychain, managed by the planning CLI. If `~/.local/bin` is already on PATH, the short `agentic-plan` command works directly. The optional `AGENTIC_PLAN_BIN_DIR` override supports an explicit alternate user-bin location.

This source-checkout symlink is a bootstrap ownership choice. The planning repository owns application releases/updates; this repository owns installation. A future Home Manager package/command handover must explicitly retire this link after validating the managed command, while preserving Keychain credentials and the same Site origin. Avoid two competing owners for this command. The Sites/D1 planning database is now the configured dynamic tracker after its hosted acceptance gate passed; Git continues to own approved specifications and evidence.
