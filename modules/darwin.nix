{ host, self, lib, desktopDefaults, ... }:
{
  nixpkgs.hostPlatform = host.system;
  system.primaryUser = host.username;
  system.configurationRevision = self.rev or self.dirtyRev or null;
  # Compatibility baseline from nix-darwin's documented simple configuration.
  system.stateVersion = 6;
  # Keep the already verified NixOS installer daemon/config at 2.35.4.
  # The pinned release otherwise selects Nix 2.34.9+1; handover is separate.
  # Supported by nix-darwin's nix.enable option. Installer enabled flakes already.
  nix.enable = false;
  users.users.${host.username}.home = host.homeDirectory;
  environment.variables.AGENTIC_ENVIRONMENT_HOST = host.inventoryId;
  # Keep existing Homebrew/CLI bootstrap tools reachable in noninteractive login
  # shells, after managed/system commands. Their owners remain unchanged.
  environment.systemPath = lib.mkAfter [ "/opt/homebrew/bin" "$HOME/.local/bin" ];
  # Home Manager's zsh (oh-my-zsh) runs compinit and sets the prompt; skip the system copies.
  programs.zsh.enableCompletion = false;
  programs.zsh.enableBashCompletion = false;
  programs.zsh.promptInit = "";
  # Add only explicitly chosen values after recording current ownership.
  system.defaults = desktopDefaults;
  # Terraform's license is unfree; it is the only such package in modules/packages.nix.
  nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [ "terraform" ];
  # Apps, fonts and the few formulas Nix does not provide (taken over from chezmoi's Brewfile).
  # Orca has no cask (the `orca` cask is an unrelated Plotly tool), so its own installer keeps it.
  # Preserve other Brew installations.
  homebrew = {
    enable = true;
    brews = [ "code-cli" "openssh" ];
    casks = [
      "antigravity-cli" "claude" "claude-code" "codex"
      "hammerspoon" "visual-studio-code" "zed"
      "bitwarden" "discord" "google-chrome" "notion"
      "docker-desktop"
      "font-fira-code-nerd-font" "font-jetbrains-mono-nerd-font" "font-meslo-lg-nerd-font"
      "vlc" "yubico-authenticator"
    ];
    onActivation = {
      autoUpdate = false;
      upgrade = false;
      cleanup = "none";
    };
  };
}
