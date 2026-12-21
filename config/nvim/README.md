# Neovim configuration

[AstroNvim](https://astronvim.com) v6 with a short list of [AstroCommunity](https://github.com/AstroNvim/astrocommunity) packs. Home Manager links `~/.config/nvim` to this folder, so edits apply without a switch and lazy.nvim writes `lazy-lock.json` here; commit it after `:Lazy update`.

- `init.lua` bootstraps lazy.nvim; `lua/lazy_setup.lua` loads AstroNvim and sets lazy.nvim options (8 parallel fetches).
- `lua/community.lua` is the whole customization: theme, language packs and tools. Add or drop a pack there.
- `.luarc.json`, `.neoconf.json`, `.stylua.toml`, `selene.toml` and `neovim.yml` configure Lua tooling for editing this config.

Plugins, Mason tools and parsers stay in `~/.local/share/nvim`, outside Git.
