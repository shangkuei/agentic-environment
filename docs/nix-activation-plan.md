# Reviewed laptop activation procedure

Build first, then review the exact built closure from a clean source revision. The original generation-one activation below is historical and has now passed. The PATH upgrade at `990b9f9…` has also been applied and directly verified. Its first actual interactive check exposed a zsh4humans policy boundary, now repaired in the [existing shell owner](shell-path-compatibility.md). Both stored activation inventories are historical and must not be rerun. Future configuration changes require a new exact build/review against the then-active system. The final immutable closure/revision and lock identity live in the generated review receipt and the context evidence, avoiding a source revision that refers to itself.

## Generation-one reviewed effects (historical)

- Nix 2.35.4, installer-managed daemon/build users and `/etc/nix/nix.conf` retain their existing owner through supported `nix.enable = false`. No daemon service is declared by this closure. A future daemon/config handover needs its own review.
- Thirteen `/etc` symlinks are declared: shell framework (`bashrc`, `zprofile`, `zshenv`, `zshrc`), empty `pam.d/sudo_local`, the per-user package profile, SSH client/server snippets, certificate bundle, terminfo and sudo TERMINFO environment policy. Existing shell files match the generated recognized-hash list; nine other destinations are absent. Activation backs up replaced recognized files as `.before-nix-darwin`. It also updates `/etc/static` and removes stale links that point into that namespace.
- Generic SSH setup generates missing RSA/ECDSA/ed25519 host keys and configures the standard host-key paths and nix-darwin authorized-key lookup. No login key is supplied and Remote Login is not enabled by this declaration. The receipt records only existing private-key metadata/size, never key contents or hashes.
- Generic activation removes `/var/lib/linux-builder` (currently absent), prepares `/run` via `/etc/synthetic.conf` and `apfs.util`, syncs the scoped `/Applications/Nix Apps` and `/Library/Fonts/Nix Fonts` locations, and loads `org.nixos.activate-system`. Existing managed apps could trigger an App Management permission prompt. The receipt records these destination states; it must be rechecked immediately before activation.
- PAM handling preserves the existing `sudo_local` include when present and removes an old nix-darwin TouchID marker if found. No new TouchID preference is chosen. The networking, firewall, power and NVRAM activation sections contain no configured changes. A legacy hosts backup would trigger restore; its absence is reviewed.
- Home Manager installs Herdr 0.9.5, Python, jq, ripgrep and its generated helpers through the per-user system profile. Its five non-forced file targets are `.cache/.keep`, `.local/state/.keep`, the two `.config/agentic-environment/*-validation.*` profiles, and `Library/Fonts/.home-manager-fonts-version`; all are absent in the reviewed first-activation state. It establishes generation/GC-root state; the integration uses driver version 1 rather than taking over a standalone Home Manager package profile.
- Existing daily Ghostty/Herdr files, shell dotfiles, chezmoi source, VS Code, Codex credentials and the bootstrap planning CLI are excluded from Home Manager targets. `desktopDefaults` is empty and no `defaults write/delete` command is generated. Desktop customization remains follow-up work.
- Switching sets the system Nix generation, executes this exact store closure, then establishes `/run/current-system` and its garbage-collection root. This is system mutation and is not an atomic rollback of every filesystem change.

## What the review can prove

`python3 scripts/review-nix-activation.py laptop` compares evaluated `system.outPath` with `result-laptop`, inventories generated destinations without printing global config contents, records source/lock/activation hashes, and writes an ignored `.runs/*-activation-review/review.json`. Its `--verify-receipt` mode rejects a dirty checkout, any compared provenance/destination change, unknown `/etc` collisions, or Home Manager destinations that are neither absent nor proven symlinks into the active system closure's Home Manager generation. The upgrade receipt also binds that exact previous active closure/revision. When Homebrew is enabled, it records and verifies the exact generated activation text and immutable Brewfile, permits only the selected already-installed Codex cask, rejects auto-update/upgrade/cleanup or extra package declarations, and binds the current Brew/Codex command identities. Preserve the same clean checkout until activation. Stop and review again if another process changes those paths.

Before generation-one activation, `/etc/synthetic.conf` was administrator-only and its run-entry count was **UNVERIFIED**. Post-activation verification now observes exactly `run → private/var/run`; the next receipt records its current readable metadata/content hash. The generated activation performs its own checks and may need a reboot if APFS cannot create `/run`. Do not change permissions or security settings merely to quiet a preflight warning. Nix daemon `trusted: false` is not an activation blocker.

The pinned `darwin-rebuild check` is **not a safe non-mutating preflight**. Its exported check flag is cleared by the activation's `env -i` shebang; it also has effects before that gate and does not cover the later `/etc` check. `--dry-run` is only a build flag here. No root check was executed. The context repository has the harmless reproduction and exact source observations in [the safety receipt](../../agentic-environment-context/.scratch/macos-environment-baseline/evidence/2026-11-19-nix-check-safety.json).

## Owner terminal procedure

For a future reviewed system change requiring sudo, the owner can use their local terminal, including the integrated ChatGPT terminal. An external terminal is not a prerequisite. The owner has reported the current shell check passing there; use the following procedure only after a new exact clean review has been explicitly handed off. First inspect the final review receipt and its exact `gitRevision`, `closure` and destination inventory. Then, from this checkout, run the following. It verifies drift before invoking sudo and uses the exact reviewed Nix executable and store closure, reproducing the profile-set/activate sequence from the pinned `darwin-rebuild switch` without rebuilding moving source. No password is captured or stored by Python.

```sh
ACTIVATION_REVIEW=$(cat .runs/nix-activation-review-latest)
python3 - "$ACTIVATION_REVIEW" <<'PY'
import json, pathlib, subprocess, sys
receipt = pathlib.Path(sys.argv[1]).resolve(strict=True)
review = json.loads(receipt.read_text())
subprocess.run([sys.executable, "scripts/review-nix-activation.py", "shangkuei-air", "--verify-receipt", str(receipt)], check=True)
subprocess.run(["/usr/bin/sudo", review["nixEnvExecutable"], "-p", "/nix/var/nix/profiles/system", "--set", review["closure"]], check=True)
subprocess.run(["/usr/bin/sudo", review["closure"] + "/activate"], check=True)
PY
```

`just activate` runs these same three steps for this Mac's profile (`AGENTIC_ENVIRONMENT_PROFILE`, set by nix-darwin; name it, e.g. `just activate shangkuei-air`, before the first activation) (verify, set the profile, activate) and prints each one.

If activation fails after setting the generation, retain its output and inspect the specific failure before retrying. Do not substitute a rebuild from newer source or bypass an unknown-file guard. This procedure is deliberately bound to the reviewed destination and previous active-system state, so a successful activation invalidates that receipt for subsequent use.

After success, run `python3 scripts/check-shell-path.py` once and `python3 scripts/check-mac.py`, verify the daemon still reports installer-owned Nix 2.35.4, inspect the managed package/config links and new shell path, then validate the separate Ghostty/Herdr GUI session and representative workflow. Mac Studio observation/reproduction and default-config cutover remain separate acceptance gates.


## Current-habits desktop activation — 2026-11-23

The selected [desktop baseline](desktop-baseline.md) adds exactly fifteen already-stored typed values: three shared Dock/Finder values and twelve laptop-only trackpad values. The selected settings match the original observation. Unset keyboard/default values are not guessed or written. The full new review receipt must include selected current preferences/types and parsed generated commands; a changed selected value invalidates the receipt before sudo. The reviewed closure restarted this user's Dock through the pinned native module. The owner has now activated exact clean revision `2bb7097d0c29ef83c715a178d67025f0838cedc2`, closure `/nix/store/lc0dngm77lm6rfm1ryym913p5l7gfdg0-darwin-system-26.05.d31953c`. Full bounded post-activation checks passed; the owner accepted desktop usability. The subsequent foreground workbench and single representative task passed their separate checks. The old review binds the prior system state and is historical: a successful activation invalidates it. No further activation is needed for later launcher/documentation-only changes.

## Herdr App/Core rebuild-profile candidate — 2026-11-23

The signed Herdr baseline (retired on 2026-12-21; see Git history) added two non-forced Home Manager files under `.config/agentic-environment/`: the artifact manifest with Nix archive dependencies and the selected program declaration. It retains the five existing Home Manager files and fifteen accepted desktop values; the pinned desktop module can restart Dock again during system activation. It also enables nix-darwin's Homebrew integration for exactly the already-installed `codex` cask, with `HOMEBREW_NO_AUTO_UPDATE=1`, `--no-upgrade` and no cleanup. Unrelated packages and the vendor App/Core update/service owners remain unchanged. No runtime bundle or active agent is replaced by this activation.

The candidate needs a fresh clean-source build and destination review. Its exact revision/closure/receipt hash are handed off in the context evidence after those checks; old receipts are invalid. The two new target paths must be absent, and the other five must be proven owned by the active generation. The explicit App configuration remains outside Home Manager; the helper only retains identical or creates absent selected content. After activation verify seven exact managed-file targets, the selected signed versions, existing agent identity/PIDs, shell paths and typed desktop settings. Fresh Studio installation and physical logout/reboot checks remain separate.
