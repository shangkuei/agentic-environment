# Bootstrapping a new profile

[繁體中文](new-profile.zh.md)

A profile is one `hosts/<name>.nix`: one user on one machine. This page is the runbook for setting one up on a new machine, written so an agent can guide the owner through it. A new profile gets its own host file and personal values, which may match another profile's. Not everything is separate: every macOS profile starts from the desktop defaults in `config/desktop/shared.nix`, and two profiles can name the same existing SMB login in `SMB_LOGINS`.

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
5. **Personal values.** Either create Vaultwarden items for the profile, or fill the ignored `config/local.env` from `config/local.env.example` (`just local-settings --ask` prompts for each value, including `AGENT_PREFERENCES`, the optional agent preferences for this machine). Items, all named `<item>/<name>` except the existing logins that `SMB_LOGINS` can name:
   - `git-identity/<name>`: login username is the Git email; fields `name`, `signing_key`, `allowed_signers`.
   - `ssh/<name>`: fields `agent_keys`, `github_identity`, and optionally `hosts` (extra `Host` blocks in ssh_config syntax, appended to `~/.ssh/config.local`).
   - `zed/<name>`: fields `github_token`, `context7_api_key`.
   - `agent-preferences/<name>`: field `preferences`, the optional agent preferences (e.g. `traditional-chinese ask-tool squash-merge`).
   - `smb/<name>`: login with the SMB user and password; shares go in `SMB_MOUNTS` in `config/local.env`. When servers have different passwords, name each one's login in `SMB_LOGINS` there instead.

   To reuse another profile's values, give the owner `bw get item <item>/<old>` → edit name → `bw create item` commands to run themselves. Then `just local-settings` writes the Git identity and SSH files.
6. **YubiKey.** `just yubikey-keys` downloads resident SSH keys into `~/.ssh`; the owner touches the key.
7. **Agent local files.** If another host's `config/agents/local/` should be reused: `just agents-restore <old-host>` (`--force` replaces changed files and keeps `*.before-restore`). Back up the new host later with `just agents-backup <name>`.
8. **Orca (macOS).** Start Orca once. Either copy another profile's snapshot to `config/orca/<name>.json` and settle each difference with `just orca-review`, or take a fresh one with `just orca-snapshot`. Commit it. A task-workspace project such as Agentic-Workflow sets `scripts.setup: orca-workspace-setup` in its `orca.yaml`; approve it once in Orca.
9. **Remote hosts (macOS, optional).** To control another Mac from this one, and the reverse, do this on both:
   - **Rex:** the owner signs in under Rex Settings > Server > Tailscale, with the same Tailscale account on both, tags and control server left empty. Keep "Limit access to your Tailscale account" on.
   - **Declare:** after activating a generation that knows the key, set `REMOTE_HOSTS` in `config/local.env` to the other machine's name and its Rex Remote Address (Rex Settings > Server).
   - **Add:** `just remote-hosts` adds the host to Rex and prints the Orca pairing steps. The owner pairs Orca, because an access link lets its holder run commands as the owner; an agent never reads or copies one.

   To recover on a reinstalled machine, repeat these steps, then revoke its old Orca access (`orca pair devices --environment local`, `orca pair revoke <id> --environment local`) and remove its old Rex device from the tailnet.
10. **New shells.** Restart Orca and open new terminals so `AGENTIC_ENVIRONMENT_PROFILE=<name>` is set; until then pass the profile explicitly.

## Checks

Run after the first activation and report any failure to the owner:

```sh
just check-agents      # agent files match their sources
just check-orca        # Orca matches config/orca/<name>.json (macOS)
just check-desktop     # declared desktop preferences
just mount             # SMB shares, if any
just check-remote-hosts  # Rex and Orca know the other machines, if any
```

Linux profiles get the shell, editors, Git, SSH and personal values only; agent files, Orca, SMB and desktop preferences are macOS-only.
