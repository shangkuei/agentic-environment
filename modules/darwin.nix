{ host, self, ... }:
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
  # Add only explicitly chosen values after recording current ownership.
  system.defaults = host.desktopDefaults;
}
