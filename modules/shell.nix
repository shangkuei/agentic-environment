{ config, lib, pkgs, host, ... }:
# Interactive zsh for macOS and Linux: oh-my-zsh plugins and a starship prompt.
# PATH entries, variables and the shared ssh-agent live here; ~/.env.zsh, where chezmoi still writes one
# (Linux), is sourced after them.
# Spec: agentic-environment-context .scratch/shell-handover/spec.md
let
  inherit (pkgs.stdenv) isDarwin isLinux;
  home = config.home.homeDirectory;
  vscodeCli = "/Applications/Visual Studio Code.app/Contents/Resources/app/bin";
  agenticRepo = host.checkout;
  k = pkgs.fetchFromGitHub {
    owner = "supercrabtree";
    repo = "k";
    rev = "e2bfbaf3b8ca92d6ffc4280211805ce4b8a8c19e";
    hash = "sha256-32rJjBzqS2e6w/L78KMNwQRg4E3sqqdAmb87XEhqbRQ=";
  };
in
{
  home.sessionVariables = {
    # Ignored files (config/local.env, config/agents/local) live only in this checkout, not in worktrees.
    AGENTIC_ENVIRONMENT_CHECKOUT = host.checkout;
    EDITOR = "nvim";
    VISUAL = "nvim";
    PAGER = "less";
    LANG = "en_US.UTF-8";
    LC_ALL = "en_US.UTF-8";
    LC_TYPE = "en_US.UTF-8";
    LC_CTYPE = "en_US.UTF-8";
    KEYTIMEOUT = "500";
    LESS = "-R -i -M -S -x4";
    LESSHISTFILE = "${config.xdg.stateHome}/less/history";
  } // lib.optionalAttrs isDarwin { BROWSER = "open"; };

  programs.zsh = {
    enable = true;
    # Keep ~/.zshrc and ~/.zprofile (Docker Desktop's PATH line) instead of moving to ZDOTDIR.
    dotDir = home;
    defaultKeymap = "emacs";
    autosuggestion.enable = true;
    syntaxHighlighting.enable = true;
    # Up/Down search history for the typed text; Ctrl-R (fzf) stays the fuzzy search.
    historySubstringSearch.enable = true;
    history = {
      path = "${config.xdg.stateHome}/zsh/history";
      size = 50000;
      save = 50000;
    };
    setOptions = [ "GLOB_DOTS" "NO_AUTO_MENU" ];
    oh-my-zsh = {
      enable = true;
      plugins = [ "aliases" "fzf" "gitignore" "sudo" "gcloud" ];
    };
    plugins = [
      { name = "fzf-tab"; src = pkgs.zsh-fzf-tab; file = "share/fzf-tab/fzf-tab.plugin.zsh"; }
      { name = "fzf-git"; src = pkgs.fzf-git-sh; file = "share/fzf-git-sh/fzf-git.sh"; }
      { name = "k"; src = k; file = "k.plugin.zsh"; }
    ];
    shellAliases.tree = "tree -a -I .git";
    initContent = lib.mkMerge [
      # Linux keeps its shared tmux session when a shell starts directly in Ghostty.
      (lib.mkIf isLinux (lib.mkOrder 400 ''
        if [[ -o interactive && -z ''${TMUX-} && ''${TERM_PROGRAM-} == ghostty &&
              -n ''${GHOSTTY_RESOURCES_DIR-} ]] && (( $+commands[tmux] )); then
          exec tmux -u new -A -s main
        fi
      ''))
      # Completion directories must be on fpath before oh-my-zsh runs compinit.
      (lib.mkOrder 550 ''
        fpath=($HOME/.config/zsh-completion $fpath)
        ${lib.optionalString isDarwin "fpath=($HOME/.docker/completions $fpath)"}
      '')
      (lib.mkOrder 1000 ''
        path=(/usr/local/sbin /usr/local/bin /usr/sbin /usr/bin /sbin /bin $path)
        export PYENV_ROOT="$HOME/.pyenv"
        if [[ -d $PYENV_ROOT/bin ]]; then
          path=($PYENV_ROOT/bin $path)
          eval "$(pyenv init - zsh)"
        fi
        path=($HOME/go/bin $HOME/.local/bin ${lib.optionalString isDarwin "/opt/homebrew/bin"} $path)
        # One ssh-agent shared by every shell at a fixed socket. Start it, and add the keys listed by
        # activation (from Vaultwarden or config/local.env), only when no agent answers there; the
        # lock stops shells that open together from racing.
        export SSH_AUTH_SOCK="''${XDG_STATE_HOME:-$HOME/.local/state}/ssh/agent.sock"
        () {
          zmodload zsh/system || return
          mkdir -p -m 700 "''${SSH_AUTH_SOCK:h}" || return
          local lock_fd agent_status key keys_file=$HOME/.config/agentic-environment/ssh-agent-keys
          : >>| "$SSH_AUTH_SOCK.lock" || return  # zsystem flock needs the file to exist
          zsystem flock -t 10 -f lock_fd "$SSH_AUTH_SOCK.lock" || return
          ssh-add -l >/dev/null 2>&1
          agent_status=$?
          if (( agent_status == 2 )); then
            rm -f "$SSH_AUTH_SOCK"
            ssh-agent -a "$SSH_AUTH_SOCK" >/dev/null && agent_status=1
          fi
          if (( agent_status == 1 )) && [[ -r $keys_file ]]; then
            for key in ''${(f)"$(<$keys_file)"}; do ssh-add -q "$key"; done
          fi
          zsystem flock -u $lock_fd
        }
        [[ -r $HOME/.env.zsh ]] && source $HOME/.env.zsh
        # Nix-provided tools win over Homebrew and system copies; drop later duplicates.
        path=($HOME/.nix-profile/bin /etc/profiles/per-user/$USER/bin /run/current-system/sw/bin
          /nix/var/nix/profiles/default/bin $path)
        typeset -U path
        ${lib.optionalString isDarwin ''
          # Prefer this VS Code application's CLI over the separate Homebrew code-cli.
          [[ -x "${vscodeCli}/code" ]] && path=("${vscodeCli}" $path)
        ''}
        alias ls="''${aliases[ls]:-ls} -A"
        autoload -Uz zmv
        unalias md 2>/dev/null  # oh-my-zsh's mkdir alias; md also enters the directory
        function md() { [[ $# == 1 ]] && mkdir -p -- "$1" && cd -- "$1" }
        compdef _directories md
        bindkey '^_' undo         # Ctrl+/
        bindkey '^[[Z' undo       # Shift+Tab
        bindkey '^[/' redo        # Option+/
        ${lib.optionalString isDarwin ''
          # Start the weekly version check on the first interactive Mac shell that needs it.
          if [[ -o interactive && -t 1 && -r "${agenticRepo}/scripts/check-updates.py" ]] &&
             (( $+commands[just] )); then
            command just --justfile "${agenticRepo}/justfile" check-updates --on-shell-open 2>/dev/null || true
          fi
        ''}
      '')
    ];
  };

  # The oh-my-zsh fzf plugin sets the key bindings; Home Manager only installs fzf.
  programs.fzf = {
    enable = true;
    enableZshIntegration = false;
    defaultCommand = "fd --type f --hidden --follow --exclude .git";
    defaultOptions = [ "--height 40%" "--reverse" "--border" ];
  };
  programs.starship.enable = true;
  # `z <dir>` jumps by frecency; `zi` picks with fzf. Replaces oh-my-zsh's z plugin.
  programs.zoxide.enable = true;
  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
    config = {
      global = { load_dotenv = true; strict_env = true; };
      whitelist.prefix = [ ];
    };
  };
}
