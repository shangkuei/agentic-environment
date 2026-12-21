{ config, pkgs, lib, ... }:
# Personal values (Git identity, SSH key paths) from Vaultwarden or the ignored config/local.env.
let
  localEnv = "${config.home.homeDirectory}/dev/shangkuei/agentic-environment/config/local.env";
in
{
  home.activation.localSettings = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.python3}/bin/python3 -B ${../scripts/local-settings.py} \
      --env ${lib.escapeShellArg localEnv} --git ${config.programs.git.package}/bin/git \
      --rbw ${pkgs.rbw}/bin/rbw
  '';
}
