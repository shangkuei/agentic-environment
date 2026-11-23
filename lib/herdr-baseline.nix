{ pkgs }:
let
  manifest = builtins.fromJSON (builtins.readFile ../config/herdr/baseline.json);
  archive = component: pkgs.fetchurl {
    url = component.url;
    sha256 = component.sha256;
  };
  archives = {
    app = archive manifest.app;
    core = archive manifest.core;
  };
in {
  inherit archives;
  config = manifest // {
    archives = builtins.mapAttrs (_: path: toString path) archives;
  };
}
