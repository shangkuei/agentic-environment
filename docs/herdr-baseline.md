# Signed Herdr App/Core baseline

The selected Apple Silicon baseline is Herdr App 0.1.17 and Core/`hc` 0.1.22. [ADR 0006](../../agentic-environment-context/docs/adr/0006-herdr-signed-bootstrap-and-native-lifecycle.md) records the ownership decision. Nix pins official release URLs and SHA-256 values, retains the archive dependencies through a generated profile, and declares the selected Homebrew Codex cask. The signed applications remain writable vendor installations with native updates. A changed installed version fails inspection and requires a reviewed baseline update; the helper never replaces or downgrades an existing application.

## Owners and paths

| Item | Owner | Selected path / behavior |
| --- | --- | --- |
| Desired artifact versions and hashes | Environment Git / Nix | `config/herdr/baseline.json`, `lib/herdr-baseline.nix`; App/Core archive package outputs |
| Installed App and updates | Signed vendor bootstrap / App updater | Existing laptop `/Applications/Herdr.app`; fresh missing-only bootstrap uses `~/Applications/Herdr.app` |
| Installed Core and updates | Signed native bundle installer / vendor update flow | `~/.local/bin/herdr-core`, `~/.local/bin/hc` and the vendor-managed active bundle |
| Core service lifecycle | Native Core on-demand startup and holder | No second permanent launchd service; existing sessions stay under their current Core |
| Selected program command | Environment declaration, explicit missing/identical-only application | `config/herdr-app/programs.json` → `~/.config/herdr-app/programs.json` |
| App preferences, layout, runtime sessions | App / user | Existing mutable state is retained; not copied into Nix |
| Core settings | Vendor defaults / user | No existing laptop `~/.config/herdr-core/config.toml`; no global setting is introduced |
| Codex installation | Homebrew | `/opt/homebrew/bin/codex`, observed 0.171.0; nix-darwin declares cask presence with activation auto-update, upgrade and cleanup disabled |
| Credentials and project trust | Provider / CLI / OS | No credentials or trust entries are installed by this baseline |

Home Manager adds two non-forced profile files: `~/.config/agentic-environment/herdr-baseline.json` (including immutable Nix archive paths) and `herdr-programs.json`. These are rebuild inputs, distinct from the App's mutable configuration. The existing five Home Manager targets, accepted desktop values and installer-owned Nix daemon retain their ownership. The retained TUI is a separate, historical accepted runtime. Daily Ghostty, shell, editor settings and unrelated Brew packages remain under their current owners. Existing chezmoi/Homebrew update routines have not been retired; they can cause version drift and belong to the staged migration audit.

## Build and check

On the observed laptop, source and live program declarations already match. After the reviewed Nix activation installs the two profiles, use:

```sh
python3 -B scripts/herdr-baseline.py inspect
python3 -B scripts/herdr-baseline.py stage --output .runs/herdr-stage-NEW
python3 -B scripts/herdr-baseline.py bootstrap --output .runs/herdr-stage-NEW
```

`inspect` checks installed signatures/versions, Homebrew Codex and the exact program declaration without starting an agent or restarting Core. `stage` extracts fresh directories only after both archive checksums match, rejects unsafe paths/links and verifies Apple signatures, bundle identifiers and developer Team `2W9652Q7QR`. `bootstrap` prints a plan; add `--apply` only for the reviewed missing-only plan. It refuses an existing conflicting command/configuration, broken Core link, ambiguous App location or version drift. Identical files and existing installations are retained. Fresh bootstrap needs Homebrew Codex installed separately first; then `inspect` proves the selected command is available.

Before profile activation, the same checks can use explicit sources:

```sh
nix build .#herdr-app-archive .#herdr-core-archive --no-link --print-out-paths
python3 -B scripts/herdr-baseline.py inspect --manifest config/herdr/baseline.json --programs config/herdr-app/programs.json
# Pass both printed archive paths to stage using --app-archive and --core-archive.
```

The behavioral bootstrap tests run with `python3 -B -m unittest discover -s scripts -p test_herdr_baseline.py -v`. An isolated native lifecycle probe is `python3 -B scripts/check-herdr-lifecycle.py --output .runs/herdr-lifecycle-NEW.json`. It creates its own unique Core/socket/config/state and disposable shell, never restarts the default Core, checks existing live terminal PIDs, and cleans only its own probe. No provider task is submitted.

## Verified lifecycle and recovery boundary

The laptop probe passed on Core 0.1.22: native `server restart` preserved the running probe's PID and processed a new input marker. Explicit stop/start restored the kept terminal as a new `/bin/sh` process, rather than rerunning its original command. The default Core identity/PID and six pre-existing live terminal PIDs remained unchanged. The probe's shell executable reports process name `bash` on this Mac; assertions use executable argv and root/foreground PID identity instead of display name.

This is actual isolated restart and explicit stop/start evidence. Physical logout/reboot and App-close recovery were not tested. Do not promise automatic agent-task resumption after stop/reboot. Inspect Core and terminals first, then explicitly resume the intended Codex/Claude conversation in its correct project. Before a manual Core operation, check `hc server --help` and positively identify the intended session; probe isolation is not permission to stop the everyday Core.

## Activation, reproduction and rollback

Build the clean laptop closure and follow the fresh [activation review](nix-activation-plan.md). The review binds the generated Brewfile and activation text, requires the existing Codex cask, disables activation upgrades/removal, and refuses destination drift. It does not apply the mutable App configuration or replace bundles. Run `inspect`, shell/desktop checks and managed-file verification after activation. A profile build alone is not an activated baseline.

The existing laptop App updated itself from 0.1.16 to 0.1.17 during this work; the artifact pin was reconciled to the actual signed installation. Both archive staging and missing-only bootstrap idempotence are laptop checks. The fresh native Core bundle installation path is prepared but has not been applied to a clean second Mac.

The owner deferred Studio reproduction until the laptop checkpoint is complete. Its Tailscale node is online, but ordinary SSH refused the connection; no remote settings were changed. Before Studio activation, observe username/home/OS, reachable authorized access, existing App/Core/Codex owners, desktop differences and the actual build platform. Use its own clean build/review and retain existing sessions/configuration. Never reuse a laptop activation receipt.

For rollback, retain the previous Nix system generation and exact review receipt. Switching back requires reviewing that generation against the then-current destinations; it does not reverse arbitrary App/Homebrew/user state. The baseline helper never replaces existing bundles, so no signed-runtime rollback occurred. If it creates missing links/configuration on a fresh host, record those exact created destinations and remove only those still matching the receipt after review; do not delete credentials, sessions, unrelated applications or an updated vendor installation. Provider-cloud menu options are explicitly selected below; remote-machine registration remains a separate choice.

## Official hosted-cloud menu options

The owner selected two additional Herdr agent-menu choices, preserving the existing local entries:

| Menu label | Program key | Launch command | Use |
| --- | --- | --- | --- |
| `claude cloud` | `claude-cloud` | Choose a Git repo (Enter=current folder), prompt for a task, then `claude --cloud "$task"` | Show the resolved Git root before task input; blank task/EOF cancels before calling Claude |
| `codex cloud` | `codex-cloud` | `/opt/homebrew/bin/codex cloud` | Open Codex Cloud's task UI; `n` composes a new task and `Ctrl+O` selects its environment |

The declarations live in `config/herdr-app/programs.json` and are applied to `~/.config/herdr-app/programs.json`. Herdr reloads this file live. Close and reopen an already-open + menu to refresh its captured agent list; the two extra labels should be enabled alongside the local Claude Code and Codex entries. The local Codex command remains `/opt/homebrew/bin/codex --no-daemon`. No local Claude override is introduced. Cloud entries explicitly copy each built-in entry's icon, `tint: false`, tile and color so the menu appearance matches its local counterpart. The commands do not select a remote Herdr machine or alter provider authentication.

The Claude entry first asks for a repository folder; Enter uses the current folder, and `~`/relative/space-containing paths are accepted without shell evaluation. It validates and displays the Git root, changes only the launcher process's working directory, then asks for a single-line task. The entry uses `/bin/sh -c` with a literal quoted task argument. This fixes the initial `--cloud requires a description` error; user text is never evaluated as shell code. `python3 -B -m unittest discover -s scripts -p test_herdr_cloud_options.py -v` checks the actual configured launcher against a disposable CLI and real temporary Git repos: all six cases pass, covering literal quoted/Unicode task arguments, current/alternate repo roots, paths with spaces, invalid repos, whitespace cancellation and EOF at either prompt. A real owned Core terminal also verified both prompts, Enter choosing the current root and empty-task cancellation. The disposable probe was cleaned up; it did not submit a task.

These are launch choices for provider-hosted tasks, rather than automatic task submissions on App startup. Choose the intended project before launching. Claude's official cloud flow can clone the GitHub remote or upload a repository bundle when no usable connected remote exists; the selected project supplies that task's source. The installed Codex 0.171.0 task UI requires an accessible provider cloud environment before submission. A Codex Cloud task contains remote agent work, but the local Herdr terminal hosts the submission/task browser rather than the cloud agent's PTY. Follow-up work is supported in the provider's cloud conversation; this does not establish `hc` terminal-level control over that hosted agent. A self-hosted remote CLI/Core workspace is a different execution mode. See [Codex Cloud](https://learn.chatgpt.com/docs/cloud). This configuration verification does not create an environment, change repository access, submit a cloud task or establish cloud-task/App status parity.

Verification covers source/applied JSON equality, unchanged local declaration, enabled entries rendered in the refreshed native menu and no App errors. It does not establish end-to-end provider execution. The Codex key bindings were checked against the installed 0.171.0 CLI's [matching tagged source](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/cloud-tasks/src/lib.rs); Claude behavior is documented in [official cloud instructions](https://code.claude.com/docs/en/claude-code-on-the-web). A changed source/profile invalidates the previous system activation receipt; use the refreshed clean-build review for the desired profile copy. The mutable App menu is already applied independently of that system activation.
