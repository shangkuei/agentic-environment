{
  description = "Personal macOS environment: laptop first, Mac Studio reproduction";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/b0d2254668e0c2a844b4fdfbcc1706d2f204f75f";
    nix-darwin.url = "github:nix-darwin/nix-darwin/d31953cf55f9027a56e9be938daf5db8c5655663";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";
    home-manager.url = "github:nix-community/home-manager/8427ce843886296bcba163ed3c6ed4368a676362";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = inputs@{ self, nixpkgs, nix-darwin, home-manager, ... }:
    let
      systems = [ "aarch64-darwin" "x86_64-darwin" ];
      eachSystem = f: nixpkgs.lib.genAttrs systems (system: f (import nixpkgs { inherit system; }));
      lib = nixpkgs.lib;
      # Every hosts/<name>.nix is a profile; `scripts/new-host.py` writes one for a new machine.
      # Checkout paths default to the GitHub owner/repo layout under ~/dev.
      hosts = lib.mapAttrs' (file: _: let
        name = lib.removeSuffix ".nix" file;
        host = import (./hosts + "/${file}");
      in lib.nameValuePair name ({
        inherit name;
        inventoryId = name;
        desktopDefaults = { };
        checkout = "${host.homeDirectory}/dev/shangkuei/agentic-environment";
        skillsCheckout = "${host.homeDirectory}/dev/shangkuei/developer-skills";
      } // host)) (lib.filterAttrs (file: type: type == "regular" && lib.hasSuffix ".nix" file) (builtins.readDir ./hosts));
      isDarwin = host: lib.hasSuffix "-darwin" (host.system or "");
      darwinHosts = lib.filterAttrs (_: isDarwin) hosts;
      linuxHosts = lib.filterAttrs (_: host: !isDarwin host) hosts;
      desktopDefaultsFor = host: lib.recursiveUpdate (import ./config/desktop/shared.nix) host.desktopDefaults;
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
      desktopDefaults = lib.mapAttrs (_: desktopDefaultsFor) darwinHosts;
      darwinConfigurations = lib.mapAttrs (_: makeHost) darwinHosts;
      # Standalone Home Manager for non-NixOS Linux (shell spec, slice 3): `<host>-x86_64` and
      # `<host>-aarch64` for each Linux host file, e.g. `home-manager switch --flake .#linux-x86_64`.
      homeConfigurations = lib.listToAttrs (lib.concatMap (host: map (arch: {
        name = "${host.name}-${arch}";
        value = home-manager.lib.homeManagerConfiguration {
          pkgs = import nixpkgs { system = "${arch}-linux"; };
          extraSpecialArgs = { inherit host; };
          modules = [ ./modules/linux-home.nix ];
        };
      }) [ "x86_64" "aarch64" ]) (lib.attrValues linuxHosts));
      devShells = eachSystem (pkgs: {
        default = pkgs.mkShell {
          packages = [ pkgs.python3 pkgs.jq pkgs.ripgrep ];
        };
      });
    };
}
