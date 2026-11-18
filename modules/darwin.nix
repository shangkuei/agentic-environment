{ host, self, ... }:
{
  nixpkgs.hostPlatform = host.system;
  system.primaryUser = host.username;
  system.configurationRevision = self.rev or self.dirtyRev or null;
  # Compatibility baseline from nix-darwin's documented simple configuration.
  system.stateVersion = 6;
  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  users.users.${host.username}.home = host.homeDirectory;
  environment.variables.AGENTIC_ENVIRONMENT_HOST = host.inventoryId;
  # Add only explicitly chosen values after recording current ownership.
  system.defaults = host.desktopDefaults;
}
