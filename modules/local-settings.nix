{ config, pkgs, lib, host, ... }:
# Personal values (Git identity, SSH key paths, SMB shares) from Vaultwarden or the ignored config/local.env.
let
  localEnv = "${host.checkout}/config/local.env";
  # smb-mount.py reads local.env through local-settings.py, and both read Vaultwarden through
  # vault_items.py, so they go to the store together.
  scripts = lib.fileset.toSource {
    root = ../scripts;
    fileset = lib.fileset.unions [ ../scripts/local-settings.py ../scripts/smb-mount.py ../scripts/vault_items.py ];
  };
  profile = lib.escapeShellArg host.name;
in
{
  home.activation.localSettings = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.python3}/bin/python3 -B ${scripts}/local-settings.py --profile ${profile} \
      --env ${lib.escapeShellArg localEnv} --git ${config.programs.git.package}/bin/git \
      --rbw ${pkgs.rbw}/bin/rbw
  '';
  # SMB shares mount at each activation, not at login; every failure is only a warning.
  home.activation.smbMount = lib.mkIf pkgs.stdenv.isDarwin (lib.hm.dag.entryAfter [ "localSettings" ] ''
    run ${pkgs.python3}/bin/python3 -B ${scripts}/smb-mount.py --activation --profile ${profile} \
      --env ${lib.escapeShellArg localEnv} --rbw ${pkgs.rbw}/bin/rbw
  '');
}
