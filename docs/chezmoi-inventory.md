# Read-only chezmoi ownership inventory

The approved [migration specification](../../agentic-environment-context/.scratch/chezmoi-to-nix/spec.md) starts with a source/target and writer inventory. This tool implements that slice; it does not transfer a target or apply configuration. The [dated context manifest](../../agentic-environment-context/.scratch/chezmoi-to-nix/evidence/2026-11-25-inventory.json) and [target/writer report](../../agentic-environment-context/docs/chezmoi-inventory.md) capture the current laptop. Live work remains `chezmoi-nix-inventory` in Sites/D1.

## Run

```sh
python3 -B scripts/inventory-chezmoi.py \
  --output .runs/chezmoi-inventory.json \
  --markdown .runs/chezmoi-inventory.md
python3 -B -m unittest discover -s scripts -p test_chezmoi_inventory.py -v
```

Defaults are the existing `~/.local/share/chezmoi` source, current user's home destination, and the installed TOML config under `XDG_CONFIG_HOME` or `~/.config`. Explicit `--source`, `--destination`, `--config` and `--chezmoi` support a different observed host. The tool refuses physical source control/template/script links and directory links before invoking chezmoi (regular `symlink_*` template files remain supported). Ordinary physical source links are recorded by lstat/link text and retained for review without reading or hashing their referents. It uses a regular-file/no-follow reader for controls/data, and refuses a symlink config, custom chezmoi hooks, dynamic external declarations requiring evaluation, report symlinks, and writes into the legacy source or managed target/directory. It writes only the explicitly requested report artifacts.

The only chezmoi commands are `managed` for effective files/symlinks and directories, and `--version`; metadata calls use `--refresh-externals=never`, `--skip-secrets`, `--no-tty` and an explicit preflighted config. Chezmoi evaluates ignore/external control templates to enumerate the effective set, including the VS Code profile guard. No file-content template rendering, `apply`, `diff`, `cat`, external refresh, application launch, shell initialization or credential-provider command is requested. Source Git metadata, Homebrew installed-version lists, public cached external Git revision, user-crontab metadata and configured launchd plist metadata are read without running their effects.

## Manifest contract

- Maps every effective managed file/symlink and directory to its source, lstat metadata, classification, exact ancestors, comparison and proposed disposition.
- Lists every tracked/untracked source file, source-only control/data inputs, nine script sources, seven exact parents and four static external declarations. Each input remains owned until its last dependent writer is retired.
- Records public non-template source/target hashes. Symlink referents are never read or hashed. Effective Git/SSH config and includes, env/Zed/Gemini/VS Code settings are treated as credential-capable; their contents/hashes are omitted. Only explicitly public `known_hosts` and `allowed_signers` may be hashed. No values from private config, mount or provider data are emitted.
- Separates declared managers, observed target/link state, automated update mechanisms and possible manual edits. Equal bytes are not proof of which process last wrote them.
- Records source-controlled package declarations separately from observed installed versions. A Brew declaration is not an artifact/version lock. The legacy global `brew upgrade` can affect tools managed by another declaration until that writer is retired.
- Rechecks source HEAD/status and the existing dirty Darwin file hash. Current target metadata is sampled again, and concurrent target changes are reported explicitly.

## Observed result and retained gates

The 2026-11-25 run covers 48 file/symlink targets, 25 directories and 64 source files; 24 plain files match source, and the global `~/AGENTS.md` differs. That global instruction file is recorded and left untouched. The physical source `CLAUDE.md` link is recorded by metadata only and retains its existing owner pending review. Eight scripts can run on apply; the ninth is the manually invoked Kali installer. A two-week script content trigger is not an independent scheduler. Current installed config has no custom hooks, declares two mounts and has `msf.enabled=false`; private mount values remain local. The two Metasploit external completions are therefore declared but conditional/inactive on this host.

The bounded manifest is complete for this laptop's effective path set and known writer classes. Live Settings Sync/account/remote-device state, fetched remote versions, arbitrary manual/scheduler writers, secret-capable effective values and Studio/other-host data remain explicit unknowns with **retain existing owner / defer handover** dispositions. Their presence does not authorize a transfer or imply that the broader migration is complete.

Two non-secret canary candidates have observed matching source/target hashes and no exact ancestor: `~/.config/nvim/.stylua.toml` and `~/.config/nvim/selene.toml`. A selected candidate still needs its reviewed per-file exclusion, non-forced Home Manager output, repeated-apply proof and bounded rollback. The Linux bootstrap can remove the whole Neovim directory; that inactive non-macOS writer remains for its later platform scope. The agreed daily Ghostty cutover, editor baseline selection, credentials and settings with unresolved owners are not canary candidates.

## Privacy and review

The generator records its own SHA-256 so a receipt can be tied to its implementation before the coordinated Git commit exists. Evidence is metadata and hashes rather than copied target content. Do not turn a withheld hash into a claim that secret values match, and do not use an absence of related launchd/user-crontab references as a proof that no other writer exists. Before a migration batch, reread the live ticket and compare the selected target's owners and exact/external/script scopes again.
