# First macOS setup slice: execution record

Observed 2026-11-18 on laptop-01, macOS 27.2.1 / arm64. This is an implementation handoff record for the context repository, not a second live tracker.

| Check | Observed result | Scope |
| --- | --- | --- |
| Herdr 0.9.5 Apple Silicon binary | Published SHA-256 `fb77c2232a05a8035421382c894392f4174e4e38a18e48af3dd0290157c3a7e2` matched; version/help executed | Repo-local bootstrap binary, not Nix activation |
| Ghostty 1.4.0 | Installed CLI version/help observed | Existing app retained |
| New Ghostty config | Explicit-file `+validate-config` returned 0 with no diagnostics outside sandbox restrictions | Configuration syntax only |
| Separate Ghostty launch | Documented `open -n` launch returned 0 with default-file loading disabled and explicit versioned config | Launch invocation, not visual verification |
| Real Herdr/Codex fixture | Actual `HERDR_ENV=1`, workspace `w1`, tab `w1:t1`, pane `w1:p1`; baseline exit 1; Codex exit 0; final five tests pass; test-file SHA unchanged | First representative task executed in the named Herdr runtime |
| Native Ghostty visual inspection | Computer-use tool denied Ghostty app access for safety reasons | UNRUN; no alternate UI automation or screenshot mechanism used |
| Nix preflight | No Nix executable; `sudo -n true` returned password required | Human administrator bootstrap required |
| Installer 2.35.4 | Official binary digest matched `42cb8b257ace0bce5a5ee0d5bc36af47a6887004c00e8801940112c6e37beca3`; help checked | No system installation occurred |
| Bash/Python syntax | Prepared scripts checked | Supports implementation readiness only |

The first task receipt is `.runs/20261118T042127Z/task-result.json`, completed `2026-11-18T04:21:53.937276+00:00`. Its ignored logs contain the baseline failure, Codex events, and final test results. The isolated fixture path is recorded in the receipt. The task request was to trim/collapse whitespace, preserve Unicode/punctuation, and reject blank task titles; only its implementation file changed.

Remaining phase gates: human Nix bootstrap; true lock generation and evaluation/build; reviewed nix-darwin/Home Manager activation; explicit desktop/system settings and observed behavior; visual confirmation of GUI config loading; Mac Studio observation, reproduction, and representative workflow; eventual everyday Ghostty cutover decision after both hosts pass. No full phase completion, headless fleet acceptance, or Tailscale setup is claimed.

The native computer-use denial is separate from filesystem sandboxing. Read-only Ghostty helper commands initially hit application initialization limits in the sandbox; verified command syntax and an escalated explicit-file validation succeeded. `+show-config` does not accept an arbitrary config-file option in 1.4.0, so it is not used as false evidence of GUI loading.

## Independent live planning integration — 2026-11-18

Fresh CLI process `--actor codex-mac-setup read planning-cli` observed version 3, status `doing`, claimant `codex-main`, last action `update`, updated at `2026-11-18T15:20:21.743Z`. A separate fresh read of `planning-board` observed the Web-edited version 2, status `doing`, actor `owner`, updated at `2026-11-18T15:21:29.522Z`. Both retained their imported Git specification references. These are actual independent-agent reads from the shared Sites/D1 service, not a local fixture or browser cache.

The Mac workstream independently read `mac-settings` at version 1/backlog/unclaimed, then claimed it at version 2 as `codex-mac-setup`. Progress updates retain the original source references and keep the task unfinished. The first Mac source baseline is `58e3f9f0cb2b452e20f89f730a910def49d99827`; the Herdr task receipt and Nix/GUI/Studio gates remain as recorded above.

The user-level planning command is installed through the reproducible bootstrap script. It links to the separate planning source checkout, preserves any unrelated existing destination, and uses the CLI's existing Keychain authorization without exposing its token. Operational tracker activation remains the root agent's separate acceptance decision.

Installer verification passed: repeated installation retained the same symlink; a temporary unrelated destination was refused and its sentinel contents stayed unchanged. `agentic-plan --help` works from the current PATH, and the installed short command independently read the live Web-edited `planning-board` version 2 through its existing Keychain authorization. No credential value was read into output or stored in this repository.


## Nix build and activation preparation — 2026-11-19 (Asia/Taipei)

Historical November 18 entries above remain observations at their original time. After the owner performed the administrator installation, direct verification observed Nix 2.35.4, executable `/nix/store/b6ghd02qvx0q5fwib5xlk8xvfkk2aqsa-nix-2.35.4/bin/nix`, and successful explicit `store info --store daemon --json` connectivity. The daemon reported `trusted: false`, which is normal untrusted-client status, not a failure requiring security changes. Receipt: `.runs/20261118T160747Z-nix-preflight.json`.

Nix generated the real `flake.lock`; SHA-256 is `b94515f9f6d6d99982e164253327c14511ab9664b03e6c81cdc7ff0e5b6fa9d2`. The first laptop build passed, then source review found that default nix-darwin management would replace the installed Nix 2.35.4 with its package Nix 2.34.9+1. The module now uses the supported `nix.enable = false` option to preserve the installer-owned daemon/version/config. That revised preliminary build also passed. Those two preliminary builds used a dirty source tree and are not evidence for the final clean revision.

The final clean source build receipt and metadata-only destination inventory are generated under ignored `.runs/`, with the latest review located by `.runs/nix-activation-review-latest`. The review refuses a built result that differs from evaluated source; its verification mode refuses source, closure, lock or destination drift from a clean receipt. Record the final exact source revision/closure in the context evidence and live planning ticket after the clean build.

The inventory covers 13 generated `/etc` symlink destinations and five dedicated Home Manager targets. Four existing shell framework files match the generated known-hash allowlist; the other nine `/etc` targets and all five Home Manager targets are absent. Daily Ghostty/Herdr/shell/Codex configs and the planning CLI link are excluded from managed targets. No desktop `defaults write/delete` commands are generated. See the [activation plan](nix-activation-plan.md) for the full generic system effects and the administrator-only limitations.

No system or Home Manager activation, root check, GUI confirmation, or Mac Studio reproduction has run. The owner must perform the exact reviewed activation in a local graphical terminal; afterward run executable checks and observe the new GUI session before advancing acceptance.


## Generation-one activation and shell compatibility follow-up — 2026-11-19

The owner completed the reviewed sudo activation. Direct post-activation receipt `.runs/20261118T165611Z-post-activation/receipt.json` observes `/run/current-system` and system generation 1 resolving to the reviewed `ry5vibvxripndhl31jhjmazd4a35l8vq` closure, configuration revision `997674ad878d2da8c7568cf2ec6ceffe74d0c533`, all thirteen `/etc` links/recognized backups and all five dedicated Home Manager target hashes. The two validation configs match the clean repository bytes; their originally evaluated source-store path was not materialized, so source-path identity alone was not used as acceptance.

Explicit managed-package execution reports Herdr 0.9.5, Python 3.13.17, jq 1.8.2 and ripgrep 15.1.0. `check-mac.py` passed with the managed bin directory selected. Installer Nix remains 2.35.4, daemon service is running, and `/etc/nix/nix.conf` plus daemon plist SHA-256 values are unchanged. The activate-system service's last exit code is 0. Protected daily configuration paths are unchanged. The synthetic run entry is now directly readable and correct.

Generic activation created the three SSH host key files (metadata only was recorded). Current bounded observation finds no loaded `com.openssh.sshd` service or sshd process; no disabled override entry was present. Preactivation Remote Login state was not captured, so no unchanged/off-toggle claim is made. Existing personal interactive shell initialization separately loads personal identities; those contents and key paths are excluded from evidence.

Post-activation command-lookup checks exposed a real scope-specific PATH regression: noninteractive login shells lose Node/planning CLI, while interactive login shells retain them but lose managed Herdr/Nix. The [minimal compatibility follow-up](shell-path-compatibility.md) preserves original user-source ownership and tool precedence. Its generated-startup fixture has a fast red/green boundary; the exact new clean build, upgrade review and later actual activation verification remain separate receipts. GUI, desktop choices, Mac Studio reproduction and default Ghostty cutover remain open.


## Actual PATH-upgrade and existing-owner repair — 2026-11-19

The owner applied Nix revision `990b9f9de676e9e0c911ecde6a0852fff3e9e035`. Receipt `.runs/20261119T014628Z-post-path-upgrade/receipt.json` directly confirms the reviewed `afhlqp39c4x3af7rkbc7q1asnd0izh0h` closure/profile/revision, all fourteen `/etc` targets, five Home Manager hashes, preserved original backups and installer daemon/config, and unchanged SSH host-key metadata. `check-mac.py` passed. Current bounded observation still found no loaded sshd service or sshd process; no private-key contents or hashes were inspected.

That checkpoint's actual `-lc` passed but `-lic` still failed: zsh4humans disables `GLOBAL_RCS`, skipping `/etc/zlogin`. The simplified generated fixture did not cover that policy and was not used to override the actual failure. The [existing-owner repair record](shell-path-compatibility.md) documents the proven cause, one-line PATH extension, preservation of existing Docker completions, exact hashes and signed source-commit gate.

After hash-guarded single-target chezmoi application (scripts excluded, externals never refreshed), actual `-lc` and `-lic` both passed, retaining the observed Homebrew interactive tool precedence. A controlled-initial-PATH actual non-login interactive probe passed too. Receipts live under `.runs/20261119T015654Z-owner-path-compatibility/`. The owner separately reported PASS in the integrated ChatGPT terminal; no direct GUI-terminal output inspection is claimed. The active Nix revision remains `990b9f9…`; subsequent operational-document edits do not imply another Nix build or activation.

A fresh named runtime explicitly used managed Herdr 0.9.5 after these fixes: `.runs/20261119T020245Z-managed-herdr-fixture/managed-task-receipt.json`. Actual context was `HERDR_ENV=1`, `w1`, `w1:t1`, `w1:p1`; baseline tests failed, Codex exited 0, all five final tests passed, protected tests stayed unchanged, and only `title.py` changed. A separate background Ghostty client attached to this isolated managed session with explicit new config/default loading disabled. `client-launch.json` and `client-provenance.json` record invocation/config evidence; this is not visual proof of GUI configuration loading. The daily Ghostty config hash remained unchanged. The previous bootstrap task receipt remains historical and was not overwritten.

GUI configuration loading, explicit desktop/system values, Mac Studio reproduction and eventual everyday Ghostty cutover remain open. The existing-owner source modification is applied but uncommitted; its normal signed commit remains required for a portable source revision. No phase-completion claim is made.


## Laptop closeout preparation — 2026-11-23

The bounded core re-audit passed under active Nix `990b9f9…`: actual login shells, managed package/config hashes, installer daemon/config and the reviewed shell-source/target hashes remain valid. `.runs/20261123T041751Z-laptop-closeout-audit/receipt.json` records the exact observations. The independently owned Codex config hash changed since the earlier inventory; its contents were not inspected or restored. Run one representative task after desktop activation to validate the current configuration.

The user selected current desktop habits. `.runs/20261123T041901Z-desktop-observation/receipt.json` captured fifteen stored typed values and seventeen unset keys. The selected [desktop baseline](desktop-baseline.md) preserves exact scopes/types and leaves unset overrides OS-owned. The preliminary dirty-source build/effect review passed; final activation requires a clean committed-source build and a new exact review. Preparation did not write preferences.

A real-TTY check exposed automatic tmux startup despite the earlier task tests. The [original-owner repair](shell-path-compatibility.md#actual-tty-automatic-tmux-repair--2026-11-23) now passes actual TTY and ordinary managed Herdr-pane readiness. Existing tmux work was preserved. The user chose unsigned local commits; reviewed chezmoi source is committed as `a434ab6…`, without global Git changes. Historical signature-pending checkpoints above are superseded.

A separate Ghostty direct marker executed once, but later same-script launcher probes did not produce markers despite `open` returning 0. No successful configured-workbench or GUI visual acceptance is inferred from those invocations. Launcher observability remains an independent open gate; no screenshot or alternate native UI inspection was used.


## Laptop desktop and foreground workflow acceptance — 2026-11-23

The owner activated clean desktop revision `2bb7097d0c29ef83c715a178d67025f0838cedc2`, closure `/nix/store/lc0dngm77lm6rfm1ryym913p5l7gfdg0-darwin-system-26.05.d31953c`, system generation 3. The full bounded receipt `.runs/20261123T055237Z-desktop-post-activation/receipt.json` passes source/profile identity, actual shell/tool checks, all fifteen selected desktop values/types, fourteen `/etc` links, five Home Manager hashes, protected source/config/backups, retained Nix 2.35.4 daemon/config, and SSH host-key metadata. Unmanaged preference reads reported unavailable and remain outside declared ownership. Current SSH observations do not establish earlier Remote Login state. The owner confirmed normal operation preserving existing habits; no reactivation is needed.

The background/foreground paired launch at `.runs/20261123T055927Z-ghostty-activation-pair/receipt.json` failed to produce a background entry but passed with a fresh foreground marker. The foreground combined chain `.runs/20261123T060343Z-foreground-herdr-chain/` retained original `--env` transport, proved the managed Herdr image and actual ordinary zsh TTY without TMUX, then ran exactly one fresh Codex fixture. The baseline failed, Codex exited 0, all five final tests passed and protected tests stayed unchanged. The same ordinary shell was foreground afterward. The owner visually accepted the matching uniquely titled window as Herdr without tmux. No native UI automation or screenshot was used.

The canonical launcher now returns success only after owned entry, matching executable, session and ordinary-pane readiness. Its normal-workbench regression `.runs/20261123T061431Z-ce00/launch.json` passed without another Codex task. `--acceptance` submits only after ordinary-pane proof and records task completion separately. The previously used acceptance-shell override did not establish that startup boundary and is superseded. The accepted task window is retained for the owner. Physical Studio observation/reproduction and eventual everyday default-config handover remain open; the laptop subset is not full phase completion. Later helper/documentation commits remain distinct from active Nix revision `2bb7097…`.
