# Agentic Environment

[繁體中文](README.zh.md)

Executable configuration, bootstrap procedures, and checks for the personal agentic environment. Approved intent and acceptance criteria live in the sibling [context repository](../agentic-environment-context/README.md); the active planning tracker owns dynamic progress.

## Everyday commands

With `just` on PATH, run `just` for the recipe list. Use `just test` for offline tests, `just versions` to compare the current Mac with repo pins, and `just build laptop` followed by `just review laptop` to prepare an activation review.

On pull request activity, GitHub Actions runs **PR tests / Offline tests** against the exact PR head. The hosted job runs `just test` in an unprivileged, network-isolated Linux container with a read-only checkout and disposable fixture storage. A new workflow can run on the PR that introduces it, but it does not backfill a check for existing pull requests. A later eligible event on an existing PR can start a run only if its resulting PR merge ref contains the workflow.

Run `just check-updates` for the upstream report and `just check-updates --last` for the last weekly result. On the configured Mac, the first interactive zsh after seven days starts the check in the background. A later shell shows a short notice when actionable findings change. Selected Homebrew tools query the public catalog directly; the wider Homebrew inventory uses the local catalog.

## Offline release preview

The [v1 release contract](docs/release-contract.md) previews candidate profiles and compares explicitly supplied versions without reading a machine or changing its configuration. It does not authorize activation or migrate daily files.

## Current tool direction

The owner now selects Herdr App with its separate herdr-core/`hc` runtime for agent workspaces, Ghostty for the terminal, Neovim for the terminal IDE and VS Code for the desktop IDE. The [App/CLI trial and ownership record](docs/herdr-app-adoption.md) links the superseding approved specification, the actual same-agent proof and future managed/editor work. The [signed App/Core baseline](docs/herdr-baseline.md) pins rebuild artifacts and defines vendor-runtime/native-lifecycle ownership; its fresh system activation requires a reviewed handoff. The TUI workflow below is the retained accepted baseline, not the new desired agent runtime. This direction does not install or migrate editor configuration by itself.

## Started macOS slice

This repository now contains pinned nix-darwin/Home Manager source, laptop and intended Mac Studio profiles, a checksum-verified Herdr TUI bootstrap, new separate-launch Ghostty/Herdr configuration, and an isolated representative Codex task. Mac work proceeds in parallel with the Sites planning service.

The laptop now runs reviewed Nix configuration `2bb7097d0c29ef83c715a178d67025f0838cedc2`. Installer-owned Nix 2.35.4 and its daemon, system/Home Manager links, actual shell commands and all fifteen selected typed desktop values pass post-activation checks. The owner confirmed that desktop behavior preserves their habits. At that checkpoint, the chezmoi shell preserved tool precedence and disabled automatic tmux startup. Later changes are recorded in the [current state](../agentic-environment-context/docs/current-state.md).

A foreground Ghostty workbench using the separate versioned profiles reached a real ordinary managed-Herdr zsh pane without TMUX. One fresh Codex task in that same pane passed the five protected tests and returned to the same shell. The owner visually accepted that uniquely titled workbench as Herdr without tmux. This closes the tested laptop setup subset; Mac Studio observation/reproduction, eventual daily-config handover and full two-Mac phase acceptance remain separate. Later launcher/documentation commits do not change the active Nix revision.

## Run the prepared workflow

From this checkout:

```sh
just bootstrap-herdr-tui
just check-mac --bootstrap-only
just workbench
```

The launcher opens a separate foreground Ghostty process with default config loading disabled, per-run titled copies of the versioned profiles and a fresh named Herdr session. It returns `WORKBENCH_READY` only after observing its owned entry, matching Herdr executable, session and an ordinary zsh pane with real TTYs and no TMUX. `open` exit 0 alone is not success. Unsupported background startup is refused; a readiness timeout preserves its run receipt for diagnosis. It does not replace the chezmoi-owned daily Ghostty config. Herdr runtime copies and receipts live in ignored `.runs/`; bootstrap binaries live in ignored `.bootstrap/`. The wrapper prefers an eventual managed `herdr` on PATH and otherwise uses the pinned bootstrap binary.

For the representative real-agent task:

```sh
just workbench --acceptance
```

A fresh isolated Git fixture is copied from `fixtures/title-normalization`. Inside a real Herdr pane, Codex implements the requested function, then five pre-existing checks run again. The runner records baseline/final exit codes and verifies that the test file is unchanged. It refuses direct execution outside Herdr. The `--acceptance` option first proves ordinary-pane readiness, then submits the task and reports `TASK_SUBMITTED`; completion is recorded separately in `task-result.json`. It does not replace the default shell with an acceptance wrapper. Each run has one task receipt and leaves its ordinary shell available. Human visual acceptance is a separate observation.

## Nix bootstrap and activation

Nix revision `2bb7097…` is active on this laptop after the initial, PATH and selected-desktop activations. The targeted user-shell repair has also completed. Do not rerun the installer or historical activation receipts. See the [actual shell compatibility record](docs/shell-path-compatibility.md). The reviewed shell-owner change is committed locally as `a434ab6…`, with unsigned local commits explicitly selected by the owner on 2026-11-23. Global signing configuration is unchanged. No sudo step is needed for that source repair. On a fresh host, run the prepared [Nix wizard](scripts/bootstrap-nix-macos.sh) in your own terminal:

```sh
scripts/bootstrap-nix-macos.sh
```

Its three stages are: review the fixed installer and scope; enter the password directly into `sudo` and review the official installer's plan; verify the Nix executable. No password is captured by this repository or an agent. The installer is pinned to NixOS/nix-installer 2.35.4 with a checked release digest. It creates the Nix store, build users, and daemon service and retains its uninstall receipt; user-profile modification is disabled. It does not activate this repository's system configuration.

Once that human step is complete:

```sh
just build laptop
```

The build script generates the real `flake.lock` with Nix and builds the selected system without switching it. Run `just review laptop` for a read-only inventory, then follow the [reviewed activation procedure](docs/nix-activation-plan.md). The initial module deliberately leaves Nix version/config/daemon management with the installer (`nix.enable = false`). The Mac Studio declaration is an intended profile; verify its actual username, home, OS, access, and host-specific settings before using it there. Do not increase state versions casually after first activation.

## Configuration ownership

- NixOS installer: installed Nix version, daemon/build users, and `/etc/nix/nix.conf`; no handover yet.
- nix-darwin: reviewed system layer and explicitly chosen desktop/system values.
- Home Manager: initial user packages, dedicated validation targets and immutable App/Core rebuild/program profiles (after the reviewed candidate activation).
- Herdr signed vendor installation/update flow: App/Core binaries and native on-demand lifecycle; see the [baseline procedure](docs/herdr-baseline.md).
- Homebrew: Codex installation; the candidate nix-darwin declaration selects its presence without activation upgrades/cleanup.
- Existing chezmoi/user sources: current shell, default Ghostty, Hammerspoon, unrelated Homebrew packages/update routines, VS Code, and agent credentials until explicit setting-by-setting handover.

See the [selected desktop baseline and checks](docs/desktop-baseline.md), [ownership map](docs/configuration-ownership.md), [verified bootstrap sources](docs/bootstrap-sources.md), and [first-run evidence summary](docs/macos-start-evidence.md). Source/schema decisions remain in the [context](../agentic-environment-context/docs/context.md), [Mac spec](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md), and [validation criteria](../agentic-environment-context/docs/validation/phase-1.md). The planning tool now has a live Sites/D1 API and a dependency-light Node CLI in its separate source checkout. Install the user bootstrap command with:

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

The installer creates `~/.local/bin/agentic-plan` as a symlink to that checkout's executable `cli/plan.mjs`; it is idempotent for the same target and refuses unrelated files or links. It requires Node >=22.16, does not change PATH or shell files, and does not read or write a token. CLI service authorization stays in the macOS login Keychain, managed by the planning CLI. If `~/.local/bin` is already on PATH, the short `agentic-plan` command works directly. The optional `AGENTIC_PLAN_BIN_DIR` override supports an explicit alternate user-bin location.

This source-checkout symlink is a bootstrap ownership choice. The planning repository owns application releases/updates; this repository owns installation. A future Home Manager package/command handover must explicitly retire this link after validating the managed command, while preserving Keychain credentials and the same Site origin. Avoid two competing owners for this command. The Sites/D1 planning database is now the configured dynamic tracker after its hosted acceptance gate passed; Git continues to own approved specifications and evidence.
