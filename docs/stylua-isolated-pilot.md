# Isolated StyLua migration pilot

This pilot preserves the non-secret StyLua preferences from the dotfiles revision `c2a77f73142bc5fff41f431d5327715f3518512b`, source `dot_config/nvim/dot_stylua.toml` (Git blob `bfcffff48e8751419dfc3a73ea6f6534c6886f1e`). It is not imported by either host configuration. It does not change the daily Neovim file, retire chezmoi, or authorize a handover. The existing release contract continues to reserve other chezmoi files.

`config/migration/stylua-pilot.nix` declares one non-forced Home Manager file when enabled and none when disabled. `fixtures/stylua-pilot/home.nix` supplies an isolated Home Manager configuration for evaluating that declaration against the repository's locked inputs. It must only be given a disposable absolute home directory, never a real home or a symlink to one. Evaluation and build alone do not demonstrate a writer handover or rollback.

## Evaluation input

On an isolated Darwin runner with the locked inputs available, create an empty disposable home outside any real home configuration, set `PILOT_HOME` to its absolute path and evaluate both states from this checkout:

```sh
for enabled in true false; do
  PILOT_ENABLED="$enabled" nix eval --impure --json --expr '
    let
      flake = builtins.getFlake (toString ./.);
      pilot = import ./fixtures/stylua-pilot/home.nix {
        inputs = flake.inputs;
        homeDirectory = builtins.getEnv "PILOT_HOME";
        username = "pilot";
        enabled = builtins.getEnv "PILOT_ENABLED" == "true";
      };
    in builtins.mapAttrs (_: value: { inherit (value) target force; }) pilot.config.home.file
  '
done
```

With the pinned inputs on Darwin, the enabled result contains four entries and the disabled result contains three. The only difference is `.config/nvim/.stylua.toml`, with its matching target and `force: false`. Home Manager also declares `.cache/.keep`, `.local/state/.keep`, and `Library/Fonts/.home-manager-fonts-version` in both states. These outputs describe the candidate, not a running generation. A runner may separately evaluate or build `pilot.activationPackage` with the same arguments; a build can require uncached dependencies and must not be represented as activation.

## Isolated rehearsal and limits

On Darwin, `python3 scripts/stylua-pilot-check.py --nixpkgs <cached-nixpkgs-source> --home-manager <cached-home-manager-source>` runs the bounded file-helper rehearsal. Supply existing Nix store source directories whose NAR hashes match `flake.lock`; the command checks those hashes against local store metadata and uses no substitutions. It needs cached evaluated Home Manager helpers and Nix shell utilities. A missing cache entry is a failure, not a generation pass. It creates a disposable home under the system temporary directory, denies network and writes outside that directory with the macOS sandbox, and deletes it afterward. It does not execute the full generation.

To test the check itself, run the same command with `--negative`; it changes `force` only in the disposable copy and must fail. The check evaluates the actual pilot, exercises the pinned file helpers in one handoff and rollback sequence, and adjusts the helper store-recognition prefix for the disposable store. It does not cover all event orders, all possible writers, or real host state.

Use disposable chezmoi source and destination directories and the exact committed pilot. Start with the pinned file as the old writer's output. Test a differing destination: the pinned Home Manager conflict check must refuse it. Equal existing content can be skipped instead of transferred, so an equal file is not evidence of a new owner. Exclude the old writer only within the disposable source, confirm its effective target set, and then exercise the new writer against the empty isolated destination. Record the link target and contents; repeat and compare those values rather than assuming link metadata is unchanged. A rerun can replace the link inode. Stop the new writer and remove its link before restoring the old writer, then verify the restored bytes and metadata and that another new-writer cleanup does not remove them.

Use the pinned Home Manager file check, link and cleanup operations only when the runner can safely confine their complete effects to the disposable home. Record which actual operations and generation scripts ran, and preserve their output. A file-script rehearsal is not a full Home Manager generation, live application workflow, or machine handover. If those cannot be run safely, record the gap rather than inferring a pass. Do not run a full legacy bootstrap or apply a host configuration for this pilot.

A later real handover remains separate: recheck actual files, exact parents, scripts, synchronizers and other writers on the target host; review the candidate and rollback; then obtain any required authorization before changing the live owner. Linux and WSL are outside this pilot.
