# Shell PATH compatibility during staged migration

**Superseded on 2026-12-21.** Home Manager's oh-my-zsh setup replaced zsh4humans, so global rc files run again and no user rc resets PATH. The `/etc/zlogin` bridge and the `check-shell-path --closure` fixture were removed; `check-shell-path` still checks the actual `-lc` and `-lic` shells. The rest of this page is history.

The PATH change was activated at `990b9f9de676e9e0c911ecde6a0852fff3e9e035`; the later current-habits desktop activation now runs `2bb7097d0c29ef83c715a178d67025f0838cedc2` with that same shell bridge. The owner's original shell sources remain owned by chezmoi/zsh4humans. Both actual login-shell modes and a controlled-initial-PATH non-login interactive shell now pass after a narrow fix in that existing owner. Documentation-only revisions after this checkpoint do not change the active Nix revision.

## Diagnosis and failed scope assumptions

Generation 1 (`997674ad…`) exposed two distinct regressions: `zsh -lc` could not resolve Node/planning CLI, while the existing interactive user rc replaced PATH and lost managed Herdr/Nix. Adding the observed Homebrew/bootstrap directories repaired noninteractive login. The generated `/etc/zlogin` bridge passed a minimal PATH-reset fixture, but actual interactive startup still failed after activation.

The actual boundary was zsh4humans' `.zshenv`, which deliberately sets `no_global_rcs`. A bounded real option probe reported `globalrcs=off`, `rcs=on`, `login=on`; native `/bin/zsh` uses `/etc/zlogin`, but skips it under that policy. An isolated automatic-startup probe passed until only `GLOBAL_RCS` was disabled, reproducing the real failure. The earlier fixture manually sourced a late user hook and therefore did not establish this framework-policy behavior. Generated-fixture success was not accepted over actual failure.

The declared Nix PATH additions remain active. The global login hook applies only where global rc files are enabled; no trap, precmd override or forced global-rc policy was added. The original framework policy and personal SSH-agent startup were retained.

## Existing-owner repair

Chezmoi maps `~/.zshrc` to `~/.config/zsh4humans/zshrc`, rendered from `dot_config/exact_zsh4humans/zshrc.tmpl`. The canonical template changed only its destructive PATH assignment into an extension:

```diff
-path=(/usr/local/sbin /usr/local/bin /usr/sbin /usr/bin /sbin /bin)
+path=(/usr/local/sbin /usr/local/bin /usr/sbin /usr/bin /sbin /bin $path)
```

The target had five local Docker Desktop completion lines absent from canonical source. Those existing lines were preserved in a Darwin-guarded template block, with the home path represented by `chezmoi.homeDir`. This reconciled existing behavior; the rendered-vs-live diff changed only the PATH line. Docker completion setup, other user configuration and source ownership were not replaced.

The later actual `.env.zsh` PATH statement prepends Go, user-bin and Homebrew directories; VS Code's existing CLI prefix is prepended afterward. A controlled fixture used that exact composition with `GLOBAL_RCS=off`: original reset failed, the extension passed, and effective Homebrew Python/jq/ripgrep precedence stayed unchanged.

The source was edited, rendered and diffed before applying **only** `~/.config/zsh4humans/zshrc`, using `--exclude scripts --refresh-externals=never`. Source/target hashes and the expected one-line target delta were checked before mutation. No full chezmoi apply, bootstrap, external refresh, sudo, framework migration or Nix reactivation occurred.

Source provenance at the applied checkpoint:

- Repository base: `668c16de32baf38829d0a41997467f492f485357` in `~/.local/share/chezmoi`.
- Modified canonical template SHA-256: `0d69464560496c9880ff524232cfec12bde500b14e5a7eddba428852ae2aa844`.
- Applied target SHA-256: `d66156a7fd8603152f85987f44f5087597f6aaeb3d6cbd88f392b2f040f3ad93`.
- At the November 19 checkpoint the source change remained uncommitted. The November 23 follow-up below supersedes that state; the base revision alone does not contain the repair.

## Actual verification

`python3 scripts/check-shell-path.py` ran once after the owner fix and passed against actual `-lc` and `-lic` shells. A separate actual `zsh -ic` probe, starting from `/usr/bin:/bin:/usr/sbin:/sbin` with the inherited Nix environment guard cleared, also passed. This closes the observed non-login interactive regression for that tested boundary; it does not prove every application-specific launch environment.

| Actual context | Python | jq | ripgrep | Herdr / Nix | Node / planning CLI |
| --- | --- | --- | --- | --- | --- |
| Noninteractive login | Managed 3.13.17 | Managed 1.8.2 | Managed 15.1.0 | Managed Herdr 0.9.5 / installer Nix 2.35.4 | Existing Homebrew Node 26.10.0 / bootstrap CLI |
| Interactive login | Existing Homebrew 3.14.8 | Existing Homebrew 1.8.2 | Existing Homebrew 15.2.0 | Managed Herdr / installer Nix available | Existing Homebrew Node / bootstrap CLI |

Receipts: `.runs/20261119T015654Z-owner-path-compatibility/{proposal.json,applied-receipt.json,non-login-check.json,source.patch,target.diff}`. Private startup stdout/stderr and personal key paths were suppressed. The owner also reported PASS in the integrated ChatGPT terminal; this is owner-attested operator-terminal evidence, separate from the agent's subprocess checks and Ghostty GUI verification.

For another host, observe its actual rc policy and source owner, then run the real command checks. GUI config loading, chosen desktop/system values, physical Mac Studio reproduction, reviewed source-history record and eventual default Ghostty cutover remain separate concerns.


## Actual-TTY automatic tmux repair — 2026-11-23

The owner reported automatic tmux attachment by terminal/project name. A real interactive PTY reproduced `TMUX=1`; a no-TTY command check and an acceptance fixture run before the final shell starts had not covered that lifecycle. The existing template explicitly selected `start-tmux command tmux ...` for both terminal branches. Removing the block alone still starts the framework's default isolated tmux.

The original chezmoi owner now explicitly sets `zstyle ':z4h:' start-tmux no` before initialization. Only that automatic-start/attach block and its comments changed in the target. Ordinary terminals remain shells; only a dedicated workbench explicitly starts Herdr. The tmux executable, configuration and existing sessions are retained. Framework global-rc policy and existing PATH/SSH-agent behavior remain unchanged.

The target-only apply used scripts-excluded/no-external-refresh flags and exact hash guards. Source SHA-256 is `cd535a902c291ed9914808b83dd45569963b74314061730e57dc0409367a0704`; target SHA-256 is `f334908d822c8c4a09b02f8a0731363b8c1abd8cbc62af87d0fba872d34254ed`. Commit `a434ab6080b2ff2ab0244b508ac16f37b2374084` saved only that reviewed canonical template, including the prior PATH/Docker repair; the unrelated `darwin.toml` hash stayed unchanged. The owner explicitly authorized unsigned local commits, so hardware signing is not a gate and global Git settings were not changed.

Actual-HOME real PTY probes in both terminal branches report a ready `/bin/zsh`, `TMUX=0`, no tmux descendants and all recorded preexisting tmux process IDs retained. An ordinary managed Herdr non-login zsh pane separately reports `HERDR_ENV=1`, real stdin/stdout TTYs and no TMUX. Receipts are under `.runs/20261123-tmux-autostart/` and `.runs/20261123T045415Z-herdr-tty-readiness/receipt.json`. Disposable temp-ZDOTDIR probes that lacked a ready marker remain explicitly unverified, not acceptance evidence.
