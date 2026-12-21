{ pkgs, host, ... }:
{
  imports = [ ./agents.nix ./editors.nix ./git.nix ./local-settings.nix ./packages.nix ./shell.nix ./ssh.nix ];
  home.username = host.username;
  home.homeDirectory = host.homeDirectory;
  home.stateVersion = "26.05";
  home.packages = [
    pkgs.python3
    pkgs.jq
    pkgs.ripgrep
  ];
  xdg.enable = true;
  # Double right-Command opens Orca.
  home.file.".hammerspoon/init.lua".source = ../config/hammerspoon/init.lua;
}
