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
  # /etc/zprofile precedes the current user's PATH-resetting ~/.zshrc. A login
  # hook runs later and only appends missing managed paths, preserving user rc.
  environment.etc."zlogin".text = builtins.readFile ../config/shell/login-path.zsh;
  # Home Manager's zsh (oh-my-zsh) runs compinit and sets the prompt; skip the system copies.
  programs.zsh.enableCompletion = false;
  programs.zsh.enableBashCompletion = false;
  programs.zsh.promptInit = "";
  # Add only explicitly chosen values after recording current ownership.
  system.defaults = desktopDefaults;
  # Agent CLIs and apps the owner selected through Homebrew. Orca has no cask (the `orca` cask is
  # an unrelated Plotly tool), so its own installer keeps it. Preserve other Brew installations.
  homebrew = {
    enable = true;
    casks = [ "antigravity-cli" "claude" "claude-code" "codex" ];
    onActivation = {
      autoUpdate = false;
      upgrade = false;
      cleanup = "none";
    };
  };
}
