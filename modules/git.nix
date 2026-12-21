{ pkgs, lib, ... }:
# Shared Git behavior and delta. Identity, signing and URL rewrites stay in chezmoi's ~/.gitconfig,
# which Git reads after this file (~/.config/git/config), because they hold personal data.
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
      # Apple's git set this in its system config; Nix git does not read that file.
      credential.helper = lib.mkIf pkgs.stdenv.isDarwin "osxkeychain";
    };
    # delta's theme collection at the packaged delta release.
    includes = [ { path = "${pkgs.delta.src}/themes.gitconfig"; } ];
  };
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
