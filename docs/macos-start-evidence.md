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
