{ config, pkgs, lib, ... }:
# Shared Git behavior and delta. The identity (name, email, signing key) is personal data, so
# activation renders it to ~/.config/git/identity, which this config includes: from the Vaultwarden
# item `git-identity` when rbw is unlocked, otherwise from the ignored config/git/local.env. ~/.gitconfig stays user-writable for `git config --global`.
let
  localEnv = "${config.home.homeDirectory}/dev/shangkuei/agentic-environment/config/git/local.env";
in
{
  programs.git = {
    enable = true;
    settings = {
      init.defaultBranch = "main";
      core = { editor = "nvim"; pager = "delta"; autocrlf = "input"; ignorecase = false; };
      pull = { rebase = true; ff = "only"; };
      push = { default = "simple"; followTags = true; };
      fetch.prune = true;
      rebase.autoStash = true;
      merge = { conflictStyle = "zdiff3"; tool = "nvim"; };
      diff = { colorMoved = "default"; algorithm = "histogram"; };
      log.abbrevCommit = true;
      status.showUntrackedFiles = "all";
      url."git@github.com:".insteadOf = "https://github.com/";
      # Apple's git set this in its system config; Nix git does not read that file.
      credential.helper = lib.mkIf pkgs.stdenv.isDarwin "osxkeychain";
    };
    # delta's theme collection at the packaged delta release.
    includes = [
      { path = "${pkgs.delta.src}/themes.gitconfig"; }
      { path = "~/.config/git/identity"; }
    ];
  };
  home.activation.gitIdentity = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.python3}/bin/python3 -B ${../scripts/git-identity.py} \
      --env ${lib.escapeShellArg localEnv} --git ${config.programs.git.package}/bin/git \
      --rbw ${pkgs.rbw}/bin/rbw
  '';
  programs.delta = {
    enable = true;
    enableGitIntegration = true;
    options = {
      hyperlinks = true;
      hyperlinks-file-link-format = "vscode://file/{path}:{line}";
      navigate = true;
      line-numbers = true;
      side-by-side = false;
    };
  };
}
