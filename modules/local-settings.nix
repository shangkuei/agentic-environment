{ config, pkgs, lib, host, ... }:
# Personal values (Git identity, SSH key paths) from Vaultwarden or the ignored config/local.env.
let
  localEnv = "${host.checkout}/config/local.env";
in
{
  home.activation.localSettings = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.python3}/bin/python3 -B ${../scripts/local-settings.py} \
      --env ${lib.escapeShellArg localEnv} --git ${config.programs.git.package}/bin/git \
      --rbw ${pkgs.rbw}/bin/rbw
  '';
}
