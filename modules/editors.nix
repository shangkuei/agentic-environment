{ config, pkgs, lib, ... }:
# Neovim: ~/.config/nvim links to config/nvim in the checkout, because lazy.nvim rewrites
# lazy-lock.json and edits should apply without a switch. Zed is a guarded copy in agents.nix
# (its secrets come from Vaultwarden). VS Code gets only the declared formatters merged in.
let
  checkout = "${config.home.homeDirectory}/dev/shangkuei/agentic-environment";
in
{
  xdg.configFile."nvim".source = config.lib.file.mkOutOfStoreSymlink "${checkout}/config/nvim";

  home.activation.vscodeFormatters = lib.mkIf pkgs.stdenv.isDarwin
    (lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      run ${pkgs.python3}/bin/python3 -B ${../scripts/vscode-settings.py} \
        --config ${../config/vscode/settings.json}
    '');
}
