# Login-shell PATH compatibility during staged migration

Generation 1 (`997674ad878d2da8c7568cf2ec6ceffe74d0c533`) activated successfully, but direct post-activation checks exposed two distinct command-lookup regressions. No user shell source was migrated.

- `/bin/zsh -lc 'node --version && "$HOME/.local/bin/agentic-plan" --help >/dev/null'` exited 127: `node` was missing. The nix-darwin system PATH omitted Homebrew and the bootstrap user-bin directory. Adding only those directories made the same command pass.
- The actual interactive login shell (`-lic`) found Node/agentic-plan, but the existing user-owned `.zshrc` replaced PATH and discarded managed Herdr/Nix directories. An empty user-rc directory retained them, isolating that boundary. Personal interactive initialization can start an ssh-agent and load identities, so iterative tests use a minimal PATH-reset fixture and suppress startup output.
- A controlled initial PATH still reproduced the system behavior, ruling out parent-process inheritance as the primary cause.

## Minimal declared bridge

`environment.systemPath` appends `/opt/homebrew/bin` and `$HOME/.local/bin` after managed/system paths for noninteractive shells. A new system-owned `/etc/zlogin`, sourced after the existing interactive user rc, appends only missing Nix-managed paths. It preserves the user's existing command precedence and leaves their `.zshrc`, chezmoi source, credentials and CLI bootstrap link untouched. `/etc/zlogin` and the user's `.zlogin` were absent before this change; the activation review records the system destination.

The pinned `programs.zsh.loginShellInit` runs in `/etc/zprofile`, before `.zshrc`, so it cannot solve the later user PATH reset. The final login hook is intentional and specific to login shells. A non-login interactive shell that executes that legacy `.zshrc` can still lose managed paths; this bridge does not claim to fix every shell type. A later explicit user-source handover can address that remaining case.

Current effective selections and intended preservation:

| Context | Python | jq | ripgrep | Herdr / Nix | Node / planning CLI |
| --- | --- | --- | --- | --- | --- |
| Noninteractive login after bridge | Managed 3.13.17 | Managed 1.8.2 | Managed 15.1.0 | Managed Herdr 0.9.5 / installer Nix 2.35.4 | Existing Homebrew Node 26.10.0 / bootstrap CLI |
| Interactive login after bridge | Existing Homebrew 3.14.8 | Existing Homebrew 1.8.2 | Existing Homebrew 15.2.0 | Appended managed Herdr / installer Nix | Existing Homebrew Node / bootstrap CLI |

The table describes the bridge's intended lookup order; actual post-upgrade shell verification remains required. Direct execution of a managed binary alone is not evidence of its interactive selection. Existing Homebrew versions are observations, not new Nix ownership.

## Verification boundary

`python3 scripts/check-shell-path.py --closure /run/current-system` reproduced both failures using the generation-one generated startup and a minimal user PATH reset. The same fixture passed against the proposed generated set-environment plus the declared login hook before the full system build. The final built closure must pass this check again. That check caught an initial full-build candidate whose direct source-path `/etc/zlogin` link was not materialized; declaring its text through `builtins.readFile` makes the pinned module produce a realized `writeText` target instead. The failed candidate was not activated.

The helper sources only generated startup plus a minimal user PATH reset in its fixture mode. It runs Node version, planning CLI help, managed Herdr version and Nix version, without authenticating or reading planning data. It prints bounded results and suppresses unrelated startup stdout/stderr. After owner activation, run `python3 scripts/check-shell-path.py` once against real `-lc` and `-lic` shells. Existing personal interactive startup may itself have side effects; no personal key paths or contents should be included in evidence.

The follow-up activation is an upgrade from the exact active generation-one closure, not a rerun of its original first-activation receipt. Upgrade review accepts only Home Manager symlinks proven to point into the active closure's generated Home Manager files tree; arbitrary files or unrelated symlinks remain collisions. Receipt verification binds the previous active closure/revision, destination metadata (including the existing `.zprofile` and absent `.zlogin`), new source revision and exact new build.
