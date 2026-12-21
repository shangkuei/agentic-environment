{ inputs, homeDirectory, username, enabled ? true }:
inputs.home-manager.lib.homeManagerConfiguration {
  pkgs = import inputs.nixpkgs { system = "aarch64-darwin"; };
  modules = [
    {
      home.username = username;
      home.homeDirectory = homeDirectory;
      home.stateVersion = "26.05";
    }
    (import ../../config/migration/stylua-pilot.nix { inherit (inputs.nixpkgs) lib; inherit enabled; })
  ];
}
