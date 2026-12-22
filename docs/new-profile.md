# Bootstrapping a new profile

A profile is one `hosts/<name>.nix`: one user on one machine. This page is the runbook for setting one up on a new machine, written so an agent can guide the owner through it. Settings are never shared between profiles; a new profile gets its own copies, which may hold the same values.

## What the agent does and what the owner does

| The agent may | Only the owner does |
| --- | --- |
| Run `just new-host`, edit and commit the host file, run `just build` and `just review` | Anything with `sudo`, including `just activate` and the bootstrap's activation step |
| Explain each step, run read-only checks, and write `bw` commands for the owner to run | Unlock `rbw` or `bw`, type passwords, touch the YubiKey |
| Copy `config/local.env.example` and fill in values the owner gives | Create or copy Vaultwarden items, push and merge |

Never read, print or commit a secret value. Emails, tokens and key file names that contain an email go to Vaultwarden or the ignored `config/local.env`, never into the repository or the Nix store. Ask before overwriting or deleting anything, and back it up first.

## Steps

1. **Name the profile.** Ask the owner for a short name (`[a-z][a-z0-9-]*`, for example `shangkuei-studio`). Profile and machine names are separate; renaming the machine is not part of this.
2. **Prerequisites (macOS).** `xcode-select --install`. Clone this repository to `~/dev/shangkuei/agentic-environment` and the skills pack to `~/dev/shangkuei/developer-skills`, or note other paths for the host file.
3. **Host file.** `just new-host <name>` writes `hosts/<name>.nix` from the current user, home and architecture. Review it with the owner:
   - `inventoryId`: the machine's id in the context repository's [hardware inventory](../../agentic-environment-context/docs/hardware.md); defaults to the profile name.
   - `checkout` and `skillsCheckout`: only when the clones are elsewhere.
   - `desktopDefaults`: leave empty unless the owner wants declared preferences; record observed values, never guessed ones (see [desktop baseline](desktop-baseline.md)).

   Git must track the file before Nix sees it: commit it.
4. **Bootstrap.** The owner runs `scripts/bootstrap-macos.sh <name>` in their own terminal (Linux: `scripts/bootstrap-linux.sh <name>`). It installs pinned Homebrew and Nix, builds, reviews, and activates with the owner's `sudo`. The agent can run `just build <name>` and `just review <name>` beforehand to catch errors.
5. **Personal values.** Either create Vaultwarden items for the profile, or fill the ignored `config/local.env` from `config/local.env.example` (`just local-settings --ask` prompts for each value, including `AGENT_PREFERENCES`, the optional agent preferences for this machine). Items, all named `<item>/<name>`:
   - `git-identity/<name>`: login username is the Git email; fields `name`, `signing_key`, `allowed_signers`.
   - `ssh/<name>`: fields `agent_keys`, `github_identity`, and optionally `hosts` (extra `Host` blocks in ssh_config syntax, appended to `~/.ssh/config.local`).
   - `zed/<name>`: fields `github_token`, `context7_api_key`.
   - `agent-preferences/<name>`: field `preferences`, the optional agent preferences (e.g. `traditional-chinese ask-tool squash-merge`).
   - `smb/<name>`: login with the SMB user and password; shares go in `SMB_MOUNTS` in `config/local.env`.

   To reuse another profile's values, give the owner `bw get item <item>/<old>` → edit name → `bw create item` commands to run themselves. Then `just local-settings` writes the Git identity and SSH files.
6. **YubiKey.** `just yubikey-keys` downloads resident SSH keys into `~/.ssh`; the owner touches the key.
7. **Agent local files.** If another host's `config/agents/local/` should be reused: `just agents-restore <old-host>` (`--force` replaces changed files and keeps `*.before-restore`). Back up the new host later with `just agents-backup <name>`.
8. **Orca (macOS).** Start Orca once. Either copy another profile's snapshot to `config/orca/<name>.json` and settle each difference with `just orca-review`, or take a fresh one with `just orca-snapshot`. Commit it. A task-workspace project such as Agentic-Workflow sets `scripts.setup: orca-workspace-setup` in its `orca.yaml`; approve it once in Orca.
9. **New shells.** Restart Orca and open new terminals so `AGENTIC_ENVIRONMENT_PROFILE=<name>` is set; until then pass the profile explicitly.

## Checks

Run after the first activation and report any failure to the owner:

```sh
just check-agents      # agent files match their sources
just check-orca        # Orca matches config/orca/<name>.json (macOS)
just check-desktop     # declared desktop preferences
just mount             # SMB shares, if any
```

Linux profiles get the shell, editors, Git, SSH and personal values only; agent files, Orca, SMB and desktop preferences are macOS-only.
