# Signed Herdr App/Core baseline

The selected Apple Silicon baseline is Herdr App 0.1.18 and Core/`hc` 0.1.22. [ADR 0006](../../agentic-environment-context/docs/adr/0006-herdr-signed-bootstrap-and-native-lifecycle.md) records the ownership decision. Nix pins official release URLs and SHA-256 values, retains the archive dependencies through a generated profile, and declares the selected Homebrew Codex cask. The signed applications remain writable vendor installations with native updates. A changed installed version fails inspection and requires a reviewed baseline update; the helper never replaces or downgrades an existing application.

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

The earlier laptop App update from 0.1.16 to 0.1.17 was reconciled in the initial candidate. On 2026-11-26 the current 0.1.18 vendor installation was verified against the official archive and the pin was reconciled again. The archive SHA-256 is `fd646b4a6db2c3e9b4700be7d10153440cb799c960b082d4ab60a5fd63f9372a`; Apple signature, identifier, developer Team and version pass, and the installed executable equals the official artifact. Existing App/Core bundles were not replaced. Both archive staging and missing-only bootstrap idempotence are laptop checks. The fresh native Core bundle installation path is prepared but has not been applied to a clean second Mac.

The owner deferred Studio reproduction until the laptop checkpoint is complete. Its Tailscale node is online, but ordinary SSH refused the connection; no remote settings were changed. Before Studio activation, observe username/home/OS, reachable authorized access, existing App/Core/Codex owners, desktop differences and the actual build platform. Use its own clean build/review and retain existing sessions/configuration. Never reuse a laptop activation receipt.

For rollback, retain the previous Nix system generation and exact review receipt. Switching back requires reviewing that generation against the then-current destinations; it does not reverse arbitrary App/Homebrew/user state. The baseline helper never replaces existing bundles, so no signed-runtime rollback occurred. If it creates missing links/configuration on a fresh host, record those exact created destinations and remove only those still matching the receipt after review; do not delete credentials, sessions, unrelated applications or an updated vendor installation. Provider-cloud menu options are explicitly selected below; remote-machine registration remains a separate choice.

## Official hosted-cloud menu options

The two additional entries retain their existing labels/icons and the local choices. Both invoke the environment-owned `herdr-cloud` command; see [the current routing and installation guide](herdr-cloud-integration.md).

| Menu label | Program key | Command | Default / explicit routes |
| --- | --- | --- | --- |
| `claude cloud` | `claude-cloud` | `herdr-cloud claude` | Enter opens the official browser picker; option 2 selects a local Git repo then a nonempty literal task; option 3 opens native `/remote-env` setup |
| `codex cloud` | `codex-cloud` | `herdr-cloud codex` | Enter opens the official current browser picker; option 2 explicitly starts the installed experimental Cloud Tasks CLI |

Declarations remain in `config/herdr-app/programs.json` and the selected live App file `~/.config/herdr-app/programs.json`. The immutable Home Manager profile is a separate rebuild input, not a second mutable writer. Local Codex stays `/opt/homebrew/bin/codex --no-daemon`. The command link is a missing/same-target source-checkout bootstrap installed by `scripts/install-herdr-cloud.py`; a future managed-package handover must retire that owner explicitly.

The 2026-11-25 launcher/routing suite passed 13 cases and the actual Core shell/menu/cancel probe passed. These local checks do not establish provider login, existing environment/repo selection or actual task/follow-up acceptance. Cloud tasks are provider-hosted work; the Herdr terminal is a launcher/client rather than that hosted agent's PTY. Keep provider credentials and project trust in their owning systems.

## macOS signature-verification context

Run signature inspection/staging from a normal authorized macOS execution context. On 2026-11-26 the restricted subprocess context reported `invalid signature`, while the identical read-only `/usr/bin/codesign --verify --deep --strict` invocation outside that sandbox passed on both installed and official 0.1.18 bundles. That diagnostic discrepancy did not justify replacing the App or relaxing verification. Signature, identifier, Team and exact-version checks remain required; unresolved failures still stop bootstrap.
