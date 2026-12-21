# Bootstrap sources and verification

Checked 2026-11-18. Exact source revisions and binary checksums live in `tools/versions.json` and `flake.nix`.

- [nix-darwin prerequisites and flake setup](https://github.com/nix-darwin/nix-darwin): requires a multi-user Nix implementation and supports flake-based system definitions. The initial release family is 26.05, pinned to a resolved commit.
- [Home Manager nix-darwin flake integration](https://nix-community.github.io/home-manager/nix-flakes/nix-darwin.html): Home Manager is integrated into the same system graph with the Nixpkgs input followed and global/user packages enabled.
- [NixOS installer](https://github.com/NixOS/nix-installer/tree/2.35.4): pinned native Apple Silicon binary, published GitHub asset digest checked; administrator installation writes system state and retains an uninstall receipt. Both plan/install require root on this host. `sudo -n true` returned password required.
- [Homebrew 7.0.21 installer package](https://github.com/Homebrew/brew/releases/tag/7.0.21): `Homebrew.pkg` with the published GitHub asset digest, checked before `installer` runs; the package is signed and notarized by Apple. Checked 2026-12-21.
- NixOS/nix-installer 2.35.4 Linux assets (`x86_64-linux`, `aarch64-linux`): published GitHub asset digests, pinned 2026-12-21 for `scripts/bootstrap-linux.sh`.
- [Herdr TUI installation](https://herdr.dev/tui/docs/install/): version 0.9.5 stable release assets and SHA-256 were read from the official manifest. The direct Apple Silicon binary passed its published checksum before execution.
- [Ghostty configuration reference](https://ghostty.org/docs/config/reference): the GUI launch uses `--config-default-files=false` and an explicit file. The installed 1.4.0 help confirms macOS GUI launches use `open -na Ghostty.app --args`.
- [Ghostty 1.4.0 validate-config implementation](https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/cli/validate_config.zig): an explicit config file starts from defaults and loads only that file and its declared includes. The action does not accept the GUI-only `config-default-files` option. The separate GUI launch retains that option.
- [Herdr agent guide](https://herdr.dev/agent-guide.md): named sessions separate runtime namespaces; terminal processes persist independently of clients. The validation runner uses its actual inherited `HERDR_ENV`/pane context; it refuses direct host-side task execution.

No global Herdr skill, Codex integration hook, credential, or shell configuration was installed by the bootstrap. File validation and binary checks are supporting evidence; GUI/agent execution, Nix activation, and second-host reproduction retain their own results.
