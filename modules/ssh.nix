{ ... }:
# Shared SSH client settings. Personal parts (which key GitHub uses) come from ~/.ssh/config.local,
# written at activation by scripts/local-settings.py. ~/.ssh/known_hosts stays user-writable;
# GitHub's public host keys are system-wide in modules/darwin.nix.
{
  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    includes = [ "~/.ssh/config.local" ];
    matchBlocks = {
      "github.com" = {
        user = "git";
        compression = true;
        addKeysToAgent = "yes";
        forwardAgent = true;
        controlMaster = "auto";
        controlPersist = "yes";
      };
      "*" = {
        serverAliveInterval = 60;
        addKeysToAgent = "no";
        forwardAgent = false;
        controlMaster = "no";
        controlPersist = "no";
        controlPath = "%d/.ssh/%C-csock";
        compression = true;
        extraOptions = {
          ConnectTimeout = "10";
          HostKeyAlgorithms = "+ssh-rsa-cert-v01@openssh.com";
          IPQoS = "none";
        };
      };
    };
  };
}
