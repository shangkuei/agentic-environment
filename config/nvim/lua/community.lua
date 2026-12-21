-- Plugins on top of AstroNvim, all from AstroCommunity. Add a pack here rather than a new file.
-- Browse: https://github.com/AstroNvim/astrocommunity/tree/main/lua/astrocommunity

---@type LazySpec
return {
  "AstroNvim/astrocommunity",

  { import = "astrocommunity.colorscheme.catppuccin", opts = { flavour = "mocha" } },
  { "AstroNvim/astroui", opts = { colorscheme = "catppuccin" } },
  { import = "astrocommunity.recipes.vscode" },
  { import = "astrocommunity.recipes.astrolsp-auto-signature-help" },

  -- Languages
  -- Infra
  { import = "astrocommunity.pack.ansible" },
  { import = "astrocommunity.pack.docker" },
  { import = "astrocommunity.pack.helm" },
  { import = "astrocommunity.pack.nix" },
  { import = "astrocommunity.pack.terraform" },
  { import = "astrocommunity.pack.yaml" },
  -- Scripts and backends
  { import = "astrocommunity.pack.bash" },
  { import = "astrocommunity.pack.cpp" },
  { import = "astrocommunity.pack.go" },
  { import = "astrocommunity.pack.golangci-lint" },
  { import = "astrocommunity.pack.lua" },
  { import = "astrocommunity.pack.ps1" },
  { import = "astrocommunity.pack.python" },
  { import = "astrocommunity.pack.rust" },
  -- Web and databases
  { import = "astrocommunity.pack.html-css" },
  { import = "astrocommunity.pack.tailwindcss" },
  { import = "astrocommunity.pack.typescript-all-in-one" },
  { import = "astrocommunity.pack.sql" },
  { import = "astrocommunity.pack.full-dadbod" }, -- :DBUI
  -- Docs and data
  { import = "astrocommunity.pack.json" },
  { import = "astrocommunity.pack.markdown" },
  { import = "astrocommunity.pack.proto" },
  { import = "astrocommunity.pack.toml" },

  -- Git
  { import = "astrocommunity.git.neogit" }, -- :Neogit
  { import = "astrocommunity.git.diffview-nvim" }, -- :Diffview*

  -- Editing and motion
  { import = "astrocommunity.editing-support.suda-vim" }, -- <leader>W: write with sudo
  { import = "astrocommunity.editing-support.todo-comments-nvim" },
  { import = "astrocommunity.editing-support.treesj" }, -- <leader>m: split/join blocks
  { import = "astrocommunity.motion.flash-nvim" }, -- /, ?, f, t
  { import = "astrocommunity.motion.mini-bracketed" }, -- [ and ]
  { import = "astrocommunity.motion.mini-surround" }, -- gz
  { import = "astrocommunity.register.nvim-neoclip-lua" }, -- <leader>fy
  { import = "astrocommunity.scrolling.neoscroll-nvim" },
  { import = "astrocommunity.search.nvim-hlslens" },
  { import = "astrocommunity.search.sad-nvim" }, -- project-wide replace

  -- Running, testing and diagnostics
  { import = "astrocommunity.code-runner.overseer-nvim" }, -- :Overseer*
  { import = "astrocommunity.diagnostics.trouble-nvim" }, -- <leader>x
  { import = "astrocommunity.test.neotest" }, -- <leader>T
}
