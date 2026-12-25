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
  # The hosts/<name>.nix profile this Mac runs; the default for just build/review/activate.
  environment.variables.AGENTIC_ENVIRONMENT_PROFILE = host.name;
  # Keep existing Homebrew/CLI bootstrap tools reachable in noninteractive login
  # shells, after managed/system commands. Their owners remain unchanged.
  environment.systemPath = lib.mkAfter [ "/opt/homebrew/bin" "$HOME/.local/bin" ];
  # GitHub's published SSH host keys, system-wide so ~/.ssh/known_hosts stays the user's own.
  programs.ssh.knownHosts = {
    github-ed25519 = { hostNames = [ "github.com" "[ssh.github.com]:443" ]; publicKey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl"; };
    github-ecdsa = { hostNames = [ "github.com" "[ssh.github.com]:443" ]; publicKey = "ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBEmKSENjQEezOmxkZMy7opKgwFB9nkt5YRrYMjNuG5N87uRgg6CLrbo5wAdT/y6v0mKV0U2w0WZ2YB/++Tpockg="; };
    github-rsa = { hostNames = [ "github.com" "[ssh.github.com]:443" ]; publicKey = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQCj7ndNxQowgcQnjshcLrqPEiiphnt+VTTvDP6mHBL9j1aNUkY4Ue1gvwnGLVlOhGeYrnZaMgRK6+PKCUXaDbC7qtbW8gIkhL7aGCsOr/C56SJMy/BCZfxd1nWzAOxSDPgVsmerOBYfNqltV9/hWCqBywINIR+5dIg6JTJ72pcEpEjcYgXkE2YEFXV1JHnsKgbLWNlhScqb2UmyRkQyytRLtL+38TGxkxCflmO+5Z8CSSNY7GidjMIZ7Q4zMjA2n1nGrlTDkzwDCsw+wqFPGQA179cnfGWOWRVruj16z6XyvxvjJwbz0wQZ75XK5tKSb7FNyeIEs4TT4jk+S4dhPeAUC5y+bDYirYgM4GC7uEnztnZyaVWQ7B381AK4Qdrwt51ZqExKbQpTUNn+EjqoTwvqNj4kqx5QUCI0ThS/YkOxJCXmPUWZbhjpCg56i+2aB6CmK2JGhn57K5mj0MNdBXA4/WnwH6XoPWJzK5Nyu2zB3nAZp+S5hpQs+p1vN1/wsjk="; };
  };
  # Hides Codex's under-development features warning for every Codex home;
  # ~/.codex/config.toml stays Codex's own and can override it.
  environment.etc."codex/config.toml".text = ''
    suppress_unstable_features_warning = true
  '';
  # Home Manager's zsh (oh-my-zsh) runs compinit and sets the prompt; skip the system copies.
  programs.zsh.enableCompletion = false;
  programs.zsh.enableBashCompletion = false;
  programs.zsh.promptInit = "";
  # Add only explicitly chosen values after recording current ownership.
  system.defaults = desktopDefaults;
  # Terraform's license is unfree; it is the only such package in modules/packages.nix.
  nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [ "terraform" ];
  # Apps, fonts and the few formulas Nix does not provide (taken over from chezmoi's Brewfile).
  # Orca comes from its own tap: the bare `orca` cask is an unrelated Plotly tool.
  # Preserve other Brew installations.
  homebrew = {
    enable = true;
    taps = [ "stablyai/orca" ];
    brews = [ "code-cli" "openssh" ];
    casks = [
      "antigravity-cli" "claude" "claude-code@latest" "codex" "rex-app" "stablyai/orca/orca"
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
