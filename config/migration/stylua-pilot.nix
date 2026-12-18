{ lib, enabled ? true, ... }:
{
  home.file = lib.mkIf enabled {
    ".config/nvim/.stylua.toml" = {
      source = ./stylua.toml;
      force = false;
    };
  };
}
