{
  description = "Personal macOS environment: laptop first, Mac Studio reproduction";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/f4244ef33645badc8157562b5e80748929b396c2";
    nix-darwin.url = "github:nix-darwin/nix-darwin/d31953cf55f9027a56e9be938daf5db8c5655663";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";
    home-manager.url = "github:nix-community/home-manager/5643e73425b85ac359ba2aaf83deae8ce1cd7968";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = inputs@{ self, nixpkgs, nix-darwin, home-manager, ... }:
    let
      systems = [ "aarch64-darwin" "x86_64-darwin" ];
      eachSystem = f: nixpkgs.lib.genAttrs systems (system: f (import nixpkgs { inherit system; }));
      desktopDefaultsFor = host: nixpkgs.lib.recursiveUpdate (import ./config/desktop/shared.nix) host.desktopDefaults;
      makeHost = host: nix-darwin.lib.darwinSystem {
        specialArgs = { inherit host self; desktopDefaults = desktopDefaultsFor host; };
        modules = [
          ./modules/darwin.nix
          home-manager.darwinModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.useUserPackages = true;
            home-manager.extraSpecialArgs = { inherit host; };
            home-manager.users.${host.username} = import ./modules/home.nix;
          }
        ];
      };
    in {
      # Read-only desired values, also used by the runnable desktop check.
      desktopDefaults = {
        laptop = desktopDefaultsFor (import ./hosts/laptop.nix);
        mac-studio = desktopDefaultsFor (import ./hosts/mac-studio.nix);
      };
      darwinConfigurations = {
        laptop = makeHost (import ./hosts/laptop.nix);
        mac-studio = makeHost (import ./hosts/mac-studio.nix);
      };
      packages = eachSystem (pkgs: {
        herdr = pkgs.callPackage ./packages/herdr.nix { };
      } // pkgs.lib.optionalAttrs (pkgs.stdenv.hostPlatform.system == "aarch64-darwin") (
        let baseline = import ./lib/herdr-baseline.nix { inherit pkgs; };
        in {
          herdr-app-archive = baseline.archives.app;
          herdr-core-archive = baseline.archives.core;
        }
      ));
      devShells = eachSystem (pkgs: {
        default = pkgs.mkShell {
          packages = [ (pkgs.callPackage ./packages/herdr.nix { }) pkgs.python3 pkgs.jq pkgs.ripgrep ];
        };
      });
    };
}
