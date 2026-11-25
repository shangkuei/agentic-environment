# Herdr provider-cloud entry points

The existing `claude cloud` and `codex cloud` names/icons remain separate from local Claude Code/Codex. Both now use the environment-owned `herdr-cloud` command. The default route opens the provider's official environment/repository picker, so the user can use the catalog associated with their provider account rather than mistaking a local folder prompt or the experimental Codex CLI list for that catalog.

## Install and use

```sh
python3 -B scripts/install-herdr-cloud.py
```

This creates only a missing `~/.local/bin/herdr-cloud` symlink to this checkout's `scripts/herdr-cloud.py`. The same target is retained without touching it; unrelated files/links are refused. The command is a source-checkout bootstrap, not a Home Manager package handover. The current Core login/profile shell resolves it successfully. The source and applied `programs.json` declarations are equal.

Open either existing cloud choice in Herdr:

| Choice | Claude | Codex |
| --- | --- | --- |
| `1` or Enter | Open `https://claude.ai/code`; select the existing cloud environment and repository there | Open `https://chatgpt.com/`; choose **Work in > Cloud**, then the existing environment and repository |
| `2` | CLI task: select a local Git folder (Enter=current), then enter a nonempty task | Open the installed experimental `codex cloud` client |
| `3` | Select a Git folder, then open Claude with `/remote-env` to choose the CLI default | Not offered; the current official picker is route 1 |
| `q` / EOF | Cancel without opening a browser or starting a provider command | Same |

Explicit terminal routes are also available:

```sh
herdr-cloud claude --mode web
herdr-cloud claude --mode setup
herdr-cloud claude --mode cli
herdr-cloud codex --mode web
herdr-cloud codex --mode cli
```

A web picker opens in the normal browser, outside Herdr's terminal. Confirm that browser uses the intended provider account/workspace. This is an honest fallback, not embedded Desktop UI or synchronization of its local/SSH profiles. No cloud task is submitted by opening the menu or official page.

## Claude environment and repository boundaries

Claude's supported `/remote-env` command lists existing cloud environments and saves the CLI default under `remote.defaultEnvironmentId`; provider settings precedence remains in force. The setup route passes that native command to Claude in the chosen project. It does not edit provider settings or infer an effective environment from partial config files. Complete any native login/project-trust prompt yourself.

The CLI task route preserves the owner's chosen behavior: repo folder first, current-folder default, validate/show the Git root, then task description. The description is a literal argument to `claude --cloud`, including quotes/Unicode; it is never evaluated as shell code. Empty input/EOF cancels. The local Git source is separate from the official web/Desktop repository catalog. Claude can clone the connected GitHub remote or upload a repository bundle according to its supported cloud flow, so choose the intended non-sensitive source before a provider acceptance run.

Observed 2026-11-25 in an actual Core terminal executing `/bin/zsh -lic`: `claude` resolves to `/opt/homebrew/bin/claude`, `CLAUDE_CONFIG_DIR` is absent, provider-specific auth/backend environment flags are absent, and `claude auth status --json` reports `loggedIn=false`, `authMethod=none`, `apiProvider=firstParty`. This establishes the checked launcher context, not the Desktop account or a permanent credential absence. The owner should run `claude auth login` in Herdr if the interactive CLI still reports no session, choose the intended account, then use route 3. No credential reset, login or project-trust acceptance was automated.

## Codex catalog boundary

The installed Homebrew Codex is 0.171.0. Its experimental Cloud Tasks picker was previously observed with only **All Environments**; on 2026-11-23 its `/backend-api/wham/environments` request returned HTTP 200 with an empty list. This is not proof that the Desktop environments do not exist. Account/workspace parity and new/Legacy Cloud compatibility remain unverified. The implementation deliberately does not recreate environments, copy private tokens, or reverse-engineer a replacement provider API.

Route 1 uses the official current Cloud environment/repository picker. Route 2 remains available for the installed client, with the catalog limitation stated before launch. A provider cloud task contains agent work; the Herdr terminal is a client/launcher rather than the hosted agent's PTY. A remote Herdr Core running a normal Codex CLI is a separate execution mode.

## Validation and remaining acceptance

```sh
python3 -B -m unittest discover -s scripts -p 'test_herdr_cloud*.py' -v
```

Thirteen local checks pass: seven actual configured-command/repo/task/setup cases and six official routing, cancellation, unknown-option and idempotent/foreign-owner installer cases. A separate actual Core login/profile terminal verified the new menu, visible environment-setup option and cancellation, then was cleaned up. The applied declaration hash and actual command resolution are recorded in context evidence. Native App status returned exit 2 during verification, so no fresh native-menu visual result is claimed.

Remaining: compare the intended provider Desktop/CLI account/workspace and catalog, let the owner choose existing environment/repo identities, then run one small task per provider using an owner-selected non-sensitive/public fixture and verify actual task environment/repo/result/follow-up. No provider task was submitted by this implementation. The ticket remains incomplete until those gates pass. Nix activation/version reconciliation is a separate workstream.

Primary references:

- [Claude cloud environment selection](https://code.claude.com/docs/en/cloud-environments#select-an-environment-from-the-cli)
- [Claude cloud repository/task behavior](https://code.claude.com/docs/en/claude-code-on-the-web)
- [Codex current cloud environments and Legacy distinction](https://learn.chatgpt.com/docs/environments/cloud-environments)
- [Codex cloud CLI reference](https://learn.chatgpt.com/docs/developer-commands?surface=cli#codex-cloud)
