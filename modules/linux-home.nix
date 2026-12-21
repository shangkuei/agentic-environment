{ pkgs, host, ... }:
# Standalone Home Manager user for non-NixOS Linux: the shared shell plus basic tools.
{
  imports = [ ./editors.nix ./git.nix ./local-settings.nix ./shell.nix ./ssh.nix ];
  home.username = host.username;
  home.homeDirectory = host.homeDirectory;
  home.stateVersion = "26.05";
  home.packages = [
    pkgs.python3
    pkgs.jq
    pkgs.ripgrep
  ];
  xdg.enable = true;
  targets.genericLinux.enable = true;
  programs.home-manager.enable = true;
}
