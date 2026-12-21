{ lib, ... }:
# Shared SSH client settings. Personal parts (which key GitHub uses) come from ~/.ssh/config.local,
# written at activation by scripts/local-settings.py. ~/.ssh/known_hosts stays user-writable;
# GitHub's public host keys are system-wide in modules/darwin.nix.
{
  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    includes = [ "~/.ssh/config.local" ];
    # Upstream directive names; "*" comes last so the github.com block wins.
    settings = {
      "github.com" = {
        User = "git";
        Compression = true;
        AddKeysToAgent = true;
        ForwardAgent = true;
        ControlMaster = "auto";
        ControlPersist = true;
      };
      "*" = lib.hm.dag.entryAfter [ "github.com" ] {
        ServerAliveInterval = 60;
        AddKeysToAgent = false;
        ForwardAgent = false;
        ControlMaster = false;
        ControlPersist = false;
        ControlPath = "%d/.ssh/%C-csock";
        Compression = true;
        ConnectTimeout = 10;
        HostKeyAlgorithms = "+ssh-rsa-cert-v01@openssh.com";
        IPQoS = "none";
      };
    };
  };
}
