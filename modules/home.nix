{ pkgs, host, ... }:
{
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
  # Dedicated validation targets avoid the current chezmoi-owned default files.
  xdg.configFile."agentic-environment/ghostty-validation.conf".source = ../config/ghostty/validation.conf;
  xdg.configFile."agentic-environment/herdr-validation.toml".source = ../config/herdr/validation.toml;
}
