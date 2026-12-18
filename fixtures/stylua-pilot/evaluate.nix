{ enabled }:
let
  nixpkgs = builtins.toPath (builtins.getEnv "PILOT_NIXPKGS");
  homeManager = builtins.toPath (builtins.getEnv "PILOT_HOME_MANAGER");
  lib = import (nixpkgs + "/lib");
  inputs = {
    nixpkgs = { outPath = nixpkgs; inherit lib; };
    home-manager.lib = import (homeManager + "/lib") { inherit lib; };
  };
  pilot = import ./home.nix {
    inherit inputs enabled;
    homeDirectory = builtins.getEnv "HOME";
    username = "pilot";
  };
  pkgs = import nixpkgs { system = "aarch64-darwin"; };
in {
  files = builtins.mapAttrs (_: value: { inherit (value) target force; }) pilot.config.home.file;
  init = pilot.config.lib.bash.initHomeManagerLib;
  check = pilot.config.home.activation.checkLinkTargets.data;
  link = pilot.config.home.activation.linkGeneration.data;
  tools = map toString [ pkgs.coreutils pkgs.findutils pkgs.bash ];
}
