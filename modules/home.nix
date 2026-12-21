{ pkgs, host, ... }:
let
  herdrBaseline = import ../lib/herdr-baseline.nix { inherit pkgs; };
in {
  imports = [ ./agents.nix ];
  home.username = host.username;
  home.homeDirectory = host.homeDirectory;
  home.stateVersion = "26.05";
  home.packages = [
    (pkgs.callPackage ../packages/herdr.nix { })
    pkgs.python3
    pkgs.jq
    pkgs.ripgrep
  ];
  xdg.enable = true;
  # Immutable, non-secret rebuild inputs; signed runtime bundles stay vendor-owned.
  xdg.configFile."agentic-environment/herdr-baseline.json".text = builtins.toJSON herdrBaseline.config;
  xdg.configFile."agentic-environment/herdr-programs.json".source = ../config/herdr-app/programs.json;
  # Dedicated validation targets avoid the current chezmoi-owned default files.
  xdg.configFile."agentic-environment/ghostty-validation.conf".source = ../config/ghostty/validation.conf;
  xdg.configFile."agentic-environment/herdr-validation.toml".source = ../config/herdr/validation.toml;
}
