{ pkgs, host, ... }:
{
  imports = [ ./agents.nix ./shell.nix ];
  home.username = host.username;
  home.homeDirectory = host.homeDirectory;
  home.stateVersion = "26.05";
  home.packages = [
    pkgs.python3
    pkgs.jq
    pkgs.ripgrep
  ];
  xdg.enable = true;
}
