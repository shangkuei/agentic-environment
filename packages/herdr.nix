{ lib, stdenvNoCC, fetchurl }:
let
  versions = builtins.fromJSON (builtins.readFile ../tools/versions.json);
  release = versions.herdr;
  asset = release.assets.${stdenvNoCC.hostPlatform.system};
in stdenvNoCC.mkDerivation {
  pname = "herdr";
  version = release.version;
  src = fetchurl { inherit (asset) url sha256; };
  dontUnpack = true;
  installPhase = ''
    runHook preInstall
    install -Dm755 "$src" "$out/bin/herdr"
    runHook postInstall
  '';
  meta = {
    description = "Pinned Herdr TUI release binary";
    homepage = "https://herdr.dev/tui/";
    license = lib.licenses.asl20;
    platforms = [ "aarch64-darwin" "x86_64-darwin" ];
    mainProgram = "herdr";
  };
}
