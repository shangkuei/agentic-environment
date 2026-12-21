# Neovim Configuration

Mirrors the [AstroNvim starter template](https://github.com/AstroNvim/template), managed by chezmoi.

## Policy

To keep merges clean when pulling upstream template updates, **only `community.lua` and this `README.md` diverge from upstream**. All other files under `exact_lua/` and the tooling configs (`dot_luarc.json`, `dot_neoconf.json`, `dot_stylua.toml`, `selene.toml`, `neovim.yml`) are kept byte-identical to upstream.

Custom user configuration goes into `community.lua` (import astrocommunity packs) or into new files added under `exact_lua/exact_plugins/` (picked up by lazy.nvim's `{ import = "plugins" }` in `lazy_setup.lua`). Do not edit the upstream-mirrored stubs.

## Layout

- `init.lua` — upstream bootstrap
- `exact_lua/`
  - `lazy_setup.lua` — upstream (AstroNvim version pinned to `^6`)
  - `community.lua` — **local** astrocommunity pack selection and theme
  - `polish.lua` — upstream stub
  - `exact_plugins/` — upstream stubs for AstroCore, AstroLSP, AstroUI, Mason, none-ls, Treesitter, user
- `dot_luarc.json`, `dot_neoconf.json`, `dot_stylua.toml`, `selene.toml`, `neovim.yml` — upstream tooling

## Fresh Install

On first launch, AstroNvim bootstraps itself via lazy.nvim:

```shell
nvim
```

## Reset

To start over, back up and remove state:

```shell
mv ~/.config/nvim ~/.config/nvim.bak
mv ~/.local/share/nvim ~/.local/share/nvim.bak
mv ~/.local/state/nvim ~/.local/state/nvim.bak
mv ~/.cache/nvim ~/.cache/nvim.bak
chezmoi apply
```
