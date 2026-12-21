{ pkgs, lib, ... }:
# Command-line tools that chezmoi's Brewfile used to install. Homebrew keeps openssh (FIDO keys and
# the shared ssh-agent), code-cli (not in nixpkgs) and the casks; see modules/darwin.nix.
let
  gccMajor = lib.versions.major pkgs.gcc.version;
  # Expose only versioned names, as Homebrew's gcc does, so `cc`, `gcc` and `c++` stay Apple clang.
  gccVersioned = pkgs.runCommand "gcc-versioned-${gccMajor}" { } ''
    mkdir -p $out/bin
    for tool in gcc g++ cpp; do
      ln -s ${pkgs.gcc}/bin/$tool $out/bin/$tool-${gccMajor}
    done
  '';
  # rbw asks for the master password through the program named by its `pinentry` setting, which
  # defaults to `pinentry`. Provide that name as the macOS dialog so rbw unlock works from any
  # terminal or agent without editing rbw's config, which holds the account email.
  pinentry = pkgs.writeShellScriptBin "pinentry" ''
    exec ${pkgs.pinentry_mac}/bin/pinentry-mac "$@"
  '';
in
{
  home.packages = with pkgs; [
    # Baseline: stable cross-platform tools where any recent version will do.
    bat bottom chezmoi curl fd gdu gh just nix-output-monitor lazygit sad watch yq-go
    clang-tools neovim pre-commit prettier shellcheck shfmt yaml-language-server
    age sops socat nmap openvpn bitwarden-cli rbw pinentry gomplate go-jsonnet jsonnet-bundler buf protoc-gen-go
    ffmpeg
    # Nix language tools for the Neovim nix pack (Mason has no nixd).
    nixd nixfmt statix deadnix
    # Version-sensitive defaults: a project or cluster that needs another version pins it in its
    # own devShell (direnv), which comes first on PATH inside that directory.
    gccVersioned go nodejs pipx pnpm rustup uv
    kubectl kubernetes-helm talosctl fluxcd cilium-cli argocd etcd mimir cmctl kustomize
    terraform terraform-docs tfsec ansible ansible-lint awscli2 cloudflared
  ];
}
