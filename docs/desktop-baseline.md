# Current desktop baseline

On 2026-11-23 the owner selected preservation of current laptop habits. Per-key `defaults read` and `read-type` captured 32 allowlisted keys on macOS 27.2.1: 15 stored values and 17 unset keys. No preference domain was dumped. The original observation is `.runs/20261123T041901Z-desktop-observation/receipt.json`; the context repository owns its versioned evidence copy.

## What is declared and where

| Scope / owner | Source | Declared values |
| --- | --- | --- |
| Intended shared baseline / nix-darwin | `config/desktop/shared.nix` | Dock recent-app section disabled; icon size plist real `43.0`; Finder column view `clmv` |
| Laptop trackpad overrides / nix-darwin | `hosts/shangkuei-air.nix` | Built-in domain: Clicking integer 0, Dragging integer 0, right click true, three-finger drag false, three-finger tap integer 0, first/second click thresholds integer 1 |
| Laptop Bluetooth trackpad preferences / nix-darwin | `hosts/shangkuei-air.nix` | Same observed first five values; thresholds were unset and are excluded |
| Inherited preferences / macOS | No new declaration | All six observed keyboard/global keys, other unset Dock/Finder keys and the two Bluetooth thresholds |
| Existing shell, Hammerspoon, VS Code, default Ghostty | Existing chezmoi/user owners | No takeover in this change |

Shared values are intended for the later reproduction profile; Mac Studio hardware/OS/access and actual deployment remain UNRUN. The laptop-only trackpad map does not flow into the Studio profile. `flake.nix` computes one recursive shared/host composition and exposes it as `desktopDefaults.<profile>`; the system module and executable check use the same result.

The pinned native `dock.tilesize` option accepts an integer, while the observed value is a plist real. Native trackpad options also write both trackpad domains and would coerce Clicking/Dragging integers to booleans or write missing Bluetooth thresholds. The supported `CustomUserPreferences` option therefore preserves those exact types/domains. Native options are used where their route/type match. No absent value is inferred from a documented OS default.

The 17 initially unset keys remain explicitly outside this setting ownership. Later bounded reads can report them as unavailable; that does not establish a fresh unset or effective-value observation. Their effective behavior is inherited from the OS, not pinned across macOS releases. This snapshot is a selected reproducible baseline, not every desktop preference or a cross-version guarantee. Future selection can add a concrete value with its own ownership check.

## Read-only checks and activation boundary

```sh
python3 scripts/check-desktop.py --profile shangkuei-air
python3 scripts/check-desktop.py --profile shangkuei-air --compare-snapshot .runs/20261123T041901Z-desktop-observation/receipt.json
```

The helper reads only the allowlist; its default mode verifies current stored values and plist types, and records remaining keys as unmanaged. `--observe` reports explicit current-to-desired deltas for pre-activation review without requiring equality; malformed values or selected read failures still fail. `--compare-snapshot` additionally refuses any declaration not stored with that same type/value in the approved observation. An unsupported or duplicate declaration fails rather than silently escaping the check. `--snapshot-only` captures the same bounded observations without Nix evaluation.

Build the laptop system before activation review. `review-nix-activation.py` records the effective shared plus host declarations, current selected preference values/types and explicit desired deltas, and checks exact generated plist commands and membership of that command fragment in the immutable built activation script. The receipt binds these selected mutable preferences as well as source/store paths and existing file metadata; verification refuses drift before sudo.

The reviewed desktop closure generated exactly 15 preference writes, with no keyboard writes, deletes or missing Bluetooth-threshold writes. Its pinned module restarted this user's Dock because a native Dock option is declared, even though the selected values already matched current preferences. No Finder restart was declared. Other generic system/Home Manager effects remain covered by the full activation inventory. Future system changes require a new exact receipt; the completed activation's receipt is historical.

The owner activated the exact clean desktop revision `2bb7097d0c29ef83c715a178d67025f0838cedc2`, closure `/nix/store/lc0dngm77lm6rfm1ryym913p5l7gfdg0-darwin-system-26.05.d31953c`. The full post-activation receipt `.runs/20261123T055237Z-desktop-post-activation/receipt.json` passes all fifteen selected values/types and bounded system/config/installer checks. The owner confirmed normal Dock/Finder/trackpad operation that preserves existing habits. The old pre-activation receipt is now historical and must not be rerun.

The current Codex configuration differs from the older task inventory; one fresh representative task after this activation passed in an already proven ordinary managed Herdr pane. Physical Studio reproduction and everyday default Ghostty cutover remain later full-phase gates.


## Local source policy and lifecycle follow-up

On 2026-11-23 the owner explicitly chose unsigned local commits for this setup. Use per-commit `--no-gpg-sign`; global Git configuration remains unchanged and no signing key is created. The earlier missing hardware key is no longer a prerequisite. The reviewed existing-shell PATH/Docker reconciliation and explicit automatic-tmux disable were saved in chezmoi commit `a434ab6080b2ff2ab0244b508ac16f37b2374084`, preserving the unrelated `darwin.toml` change.

The actual TTY lifecycle check now passes in Ghostty and ordinary-terminal identifiers, and an ordinary Nix-managed Herdr non-login zsh pane reported real TTYs, `HERDR_ENV=1` and no TMUX. This precedes any representative task. Earlier five-test runs under the acceptance-shell override did not establish the normal-shell startup boundary. The final task did run in a proven ordinary Herdr pane after desktop activation, as recorded below.

A bounded same-payload pair observed no entry for background `open -g`, followed by a fresh marker for ordinary foreground launch. This supports a local activation-boundary diagnosis; it does not attribute the failure to `--env`. The foreground chain then reached managed Herdr and ordinary zsh with real TTYs and no TMUX. In `.runs/20261123T060343Z-foreground-herdr-chain/`, `pane-ready.json`, `task-result.json` and `workflow-result.json` establish readiness before the single task, five-test success with unchanged protected tests, and return to the same ordinary shell. The owner visually confirmed Herdr without tmux in the matching uniquely titled window. Native UI automation was not used; its earlier denial remains historical.

The canonical launcher now uses foreground startup, unique runtime titles and bounded entry/session/ordinary-pane proof. `.runs/20261123T061431Z-ce00/launch.json` is its successful normal-workbench regression; no second Codex task was run for option wiring. These helper/doc changes do not rebuild or reactivate the desktop system.
