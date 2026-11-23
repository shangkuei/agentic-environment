# Herdr App/Core trial and development-tool direction

The owner selected Herdr App with herdr-core (`hc`) for agent multi-task work on 2026-11-23. Ghostty is the terminal, Neovim the terminal IDE, and VS Code the desktop IDE. The approved [adoption specification](../../agentic-environment-context/.scratch/herdr-app-adoption/spec.md) and [ADR 0005](../../agentic-environment-context/docs/adr/0005-herdr-app-and-development-tool-roles.md) supersede the older TUI runtime target. Existing accepted TUI work and its evidence remain intact. Dynamic work is in Sites/D1.

## Installed ownership and commands

The trial observed Herdr App 0.1.16 at `/Applications/Herdr.app/Contents/MacOS/Herdr`, reached through `~/.local/bin/herdr-app`, and Core/CLI 0.1.22 through `~/.local/bin/hc` into its existing user installation. The observed Core service is PID `58933`, version 0.1.22, with its actual image matching the existing `hc` target (`core-service-identity.json`). Neither is managed by the current Nix baseline; version/configuration/service ownership requires an explicit later handover. `hc` is a separate runtime from the retained Herdr TUI 0.9.5. No Core update, global IDE configuration change or Nix activation occurred for this trial.

Read installed `herdr-app --skill`, `hc --skill`, and `~/.config/herdr-app/AGENTS.md` before operating them. The native App command `herdr-app do space.new` with a unique name, explicit fixture folder, interactive Codex `argv` and first `task` returns space/tab/terminal IDs. Use those exact IDs. The installed Codex supports `--no-daemon`, `--no-alt-screen` and `--sandbox workspace-write`, enabling one separately observable interactive agent without bypassing the host sandbox. App task delivery is not proof of completion.

Use `hc get <terminal> --json`, `hc read <terminal>`, `hc send <terminal> <followup> --json` and `hc wait <terminal> --timeout 20 --json` for the same terminal. Read only owned trial content and redact inherited SSH-agent startup notices before retaining/outputting terminal text. Do not count an echoed prompt as a completed command. `herdr-app do agent.focus --terminal <id>` and native `status`/`ls` verify that the App selects that same agent; the owner separately confirms the visible result. Do not restart the person's App/Core, inspect unrelated terminals or replace existing TUI sessions.

## Single-agent trial evidence

The owned run is `.runs/20261123T063609Z-herdr-app-trial/`, space `Env App Trial 063609-666f`, Core terminal `t11`. The App-created interactive Codex process stayed PID `47586`, root shell PID `47573`, through its App-origin fixture turn and `hc`-origin follow-up. Its actual image is the existing ChatGPT-bundled Codex CLI 0.171.0-alpha.13. Initial/after-App/after-hc receipts bind the same canonical isolated fixture directory. App native state points to the corresponding space/tab/pane and agent `t11`.

The first turn wrote a positive `app-control.json` with the unique App nonce and actual `HC_TERMINAL_ID`, implemented the existing title-normalization fixture, and its observed tool trace reported five passing tests with the protected test file unchanged. The follow-up wrote `hc-control.json` with a distinct CLI nonce, the actual same terminal/cwd and the App nonce read from the existing file. It did not repeat implementation or tests. `two-turn-result.json` records both positive files and stable process identity; `app-focused-after-hc.json` records native App selection. Core reported completed agent turns, distinct from an inference based on screen words. Human App observation is recorded separately in the context repository.

Run the read-only evidence check while this owned trial is retained:

```sh
python3 scripts/check-herdr-app-trial.py "$(cat .runs/herdr-app-trial-latest)"
```

It checks current App/Core identity, before/after PID/cwd, exact App selection, both task-owned nonce files and protected-file integrity. It returns `PROGRAMMATIC_PASS` only for those checks. It never sends input, accepts trust, reruns tests or claims multi-task/Studio acceptance. A completed/cleaned terminal or deleted temporary fixture requires a fresh explicitly owned trial, not replaying stale identity receipts as live proof.

## Trust decision and evidence limits

Codex initially paused at its native folder-trust prompt. Automatic approval review rejected accepting it under the trial's initial no-configuration-change scope because the choice persists a project trust decision. No trust input was sent. The owner subsequently explicitly authorized trusting only this canonical isolated fixture. Before any key was sent, a guard found that the prompt was already gone and the project entry already trusted; it again sent no input. The earlier acceptance sequence is unknown and is not attributed to the agent or owner.

`trust-resolution.json` preserves the explicit grant, current focused trust observation, `nativeKeySentByThisAgent=false`, and the absence of an independent pre-write snapshot. No complete before/after configuration-delta claim is made. [Official Codex configuration documentation](https://learn.chatgpt.com/docs/config-file/config-reference) defines per-project `trust_level`; trusting permits the selected project's local configuration layers. Existing user config remains owned by the user/Codex, and no manual trust override or broad policy change was applied. Cleanup of the retained one-project trust entry requires a separate scoped owner decision after the trial is no longer needed.

## Codex menu executable lookup on the laptop

The 2026-11-23 UI follow-up found Codex disabled as `not installed`. The existing CLI lives inside ChatGPT's signed application bundle; neither Core's PATH nor its login/interactive shell could resolve the bare `codex` command. The absolute executable's version check succeeded. The earlier trial supplied that absolute path explicitly, so it did not establish default-menu discoverability.

The supported per-program override is [config/herdr-app/programs.json](../config/herdr-app/programs.json). The initial repair changed only `programs.codex.run` to the then-selected bundled executable and retained Herdr's `--no-daemon` argument. The owner subsequently selected Homebrew Codex; the current declaration follows the switch below. Herdr documents login-profile lookup, a short installation-check cache and immediate rechecking when commands change in its generated `~/.config/herdr-app/AGENTS.md`. Its shipped menu code remains unchanged.

The environment repository owns this one source file. It is copied to `~/.config/herdr-app/programs.json` as an explicit manual bootstrap while broader App/Core management remains pending. The destination was absent at the first application. For a repeat, compare any existing destination and reconcile it before copying; do not overwrite unrelated program entries. Reopen the new-agent menu after applying and verify Codex becomes selectable. The original path repair did not install another Codex, change authentication/trust, or activate Nix. The later package choice is recorded separately below.

A menu availability check and an actual UI-origin launch are separate from the older explicit-argv App/CLI trial. Keep their observed outcomes in the context repository. The runtime directory, login prompt and per-project trust are handled by Codex after executable discovery; a working menu alone does not establish those checks.

## Homebrew Codex switch

On 2026-11-23 the owner requested installing Codex with Homebrew and switching to it. `brew install --cask codex` installed stable 0.171.0 at `/opt/homebrew/bin/codex`, resolved to `/opt/homebrew/Caskroom/codex/0.171.0/bin/codex`. The version and existing ChatGPT login were verified through the new executable, and `--no-daemon` remains supported. Authentication and project trust were not replaced or copied.

The current [program declaration](../config/herdr-app/programs.json) uses that explicit Homebrew path plus `--no-daemon`; source and applied configuration match. A refreshed menu reports Codex installed with the exact declared command. A separate background App tab `Brew Codex 0.171.0` in the retained trusted fixture starts terminal `t16`, whose actual foreground command is the Homebrew executable and whose reported state is `idle`. This is startup/authentication verification, not another coding task or full multi-task acceptance. Existing terminals, including the earlier bundled-CLI agent, were preserved.

Homebrew owns the installed executable. Nix declaration of the selected cask and its update/version policy is planned in the [configuration migration](../../agentic-environment-context/docs/chezmoi-to-nix-migration.md). This manual install/switch required no Nix activation. The current ChatGPT process can retain its injected bundled-CLI PATH; the Herdr declaration chooses Homebrew explicitly, and ordinary Core lookup is checked separately.

## Remaining work

The shared-agent trial is one real agent, not simultaneous multi-task isolation or orchestration parity. Live follow-ups are `herdr-app-core-baseline`, `herdr-app-multitask`, `firstmate-core-compatibility`, `neovim-baseline` and `vscode-baseline`. Current-installed-Core multi-task tests and Firstmate compatibility research can proceed in parallel with managed App/Core packaging/configuration work after the shared-agent trial. Reproducible packaging is required for managed deployment/Studio reproduction; it is not a prerequisite for researching compatibility or testing current-runtime behavior. Observe owners before selecting App/Core packaging, service lifecycle, editor settings/plugins/language tooling or Settings Sync boundaries. Verify Firstmate's actual Core compatibility or an explicit adapter before using it for this runtime. Physical Studio reproduction and later everyday Ghostty handover remain open. The active Nix desktop revision stays `2bb7097…`; App-trial helper/documentation commits do not reactivate it.

## Reproducible signed-runtime candidate

The subsequent [App/Core baseline](herdr-baseline.md) selects checksum-pinned archives, vendor-owned signed installations and native lifecycle, with two immutable Home Manager profiles and a Codex-only Homebrew declaration. App 0.1.17/Core 0.1.22 staging and isolated native recovery are verified on this laptop. This supersedes the earlier planned ownership choice, while preserving the trial's dated 0.1.16 observation. The exact clean closure, activation receipt and actual activation outcome are recorded separately; documentation/source changes alone do not activate the candidate. Studio reproduction is deferred by the owner until the laptop is finished.
