<!-- source-sha256: 8e12ee08c73842d278cbb1be424e3100a3c4e9d7efee6de16c3078f00e2475b7 -->

# 設定權責

[English](configuration-ownership.md)

說明 macOS 上每項設定由誰寫入、先前由誰管理，以及變更如何套用到機器。每項設定只有一個管理者。

| 範圍 | 先前 | 目前的管理者 | 說明 |
| --- | --- | --- | --- |
| Nix 版本／daemon／建置使用者／`/etc/nix/nix.conf` | NixOS 安裝器 2.35.4 | 保留安裝器；`nix.enable = false` | 刻意延後交接：否則固定版本的 nix-darwin 會選用 Nix 2.34.9+1 |
| 系統 `/etc` 架構、App／字型目錄、activate-system 服務、系統 profile | — | nix-darwin | `just review` 記錄產生的動作與目的地的中繼資料；`just activate` 會先重新驗證該審閱紀錄，再用 `sudo` 切換 |
| 使用者 shell 設定 | chezmoi 的 zsh4humans 與 powerlevel10k | [Shell 模組](../modules/shell.nix)：zsh 搭配 oh-my-zsh、fzf-tab、fzf-git.sh、k、history-substring-search、starship、fzf、zoxide 與 direnv。Home Manager 管理 `~/.zshrc`、`~/.zshenv`、`~/.config/direnv`、PATH 項目、變數與共用的 ssh-agent；`~/.env.zsh` 只在 Linux 上載入，那裡仍由 chezmoi 寫入；macOS 上殘留的複本曾讓每個 shell 各啟動一個 ssh-agent；Docker Desktop 保留 `~/.zprofile` | 於 2026-12-21 取代 zsh4humans 與 powerlevel10k。全域 rc 檔會再次執行；系統 zshrc 略過 compinit 與它的提示列。沒有任何 shell 會自動啟動 tmux。[規格](../../agentic-environment-context/.scratch/shell-handover/spec.zh.md) |
| 規劃 CLI 的使用者指令 | —（服務授權在 macOS 的登入鑰匙圈） | 環境初始安裝的符號連結，日後交給 Home Manager | `scripts/install-planning-cli.sh <source-checkout>` 只在連結不存在或目標相同時建立連結；經驗證的 Nix 套件接手管理時，須明確退役這個連結；憑證留在 CLI／鑰匙圈 |
| Agent CLI 與 App | 手動以 Homebrew 安裝；Orca 來自它自己的安裝程式；保留使用者的登入狀態 | nix-darwin 宣告 cask `codex`、`claude`、`claude-code@latest`（latest 頻道，不是 stable 的 `claude-code`）、`antigravity-cli`、`rex-app` 與 `stablyai/orca/orca`（來自 `stablyai/orca` tap），啟用時不升級、不清理 | 憑證不會複製到 Nix。Rex（Superlogical）是 Orca 專案以外工作用的終端機；它用 `rex skill setup` 安裝自己的 agent skill 與 hook。Orca 與 Rex 會在兩次啟用之間自行更新。務必使用 Orca 的完整 cask 名稱：單獨的 `orca` cask 是無關的 Plotly 工具。手動安裝的 `/Applications/Orca.app` 必須在啟用前以 `brew install --cask --adopt stablyai/orca/orca` 接管一次，否則安裝會失敗 |
| Agent 指示、設定、hook、skill | 各 App 自己的檔案 | [`config/agents/`](../config/agents/README.zh.md)，各主機的設定與 hook 放在被 Git 忽略的 `config/agents/local/`；由 Home Manager 建立連結與受保護的複本 | 2026-12-21 啟用。有變更的檔案只依 `just agents-review` 的決定寫入 |
| Codex 系統預設值（`/etc/codex/config.toml`） | — | nix-darwin（`modules/darwin.nix`） | 只設定 `suppress_unstable_features_warning = true`，為這台 Mac 上的每個 Codex home 隱藏開發中功能的警告。`~/.codex/config.toml` 仍由 Codex 管理，並會覆蓋這個檔案的值 |
| 選定的桌面／系統偏好 | macOS，手動設定；擁有者於 2026-11-23 保留目前的習慣 | nix-darwin 恰好管理 15 個已儲存的鍵 | 共用的 Dock／Finder 來源，加上筆電專屬的確切觸控板 domain；17 個未設定的鍵仍歸作業系統管理。見[桌面基線](desktop-baseline.zh.md) |
| 命令列套件與其他 Homebrew 項目 | chezmoi 的 macOS Brewfile bootstrap（已退役） | `modules/packages.nix`（Home Manager）包含 CLI 工具：穩定的工具，加上可由專案 devShell 覆蓋的版本敏感預設值。nix-darwin 宣告其餘的 formula（供 FIDO 金鑰與共用 agent 使用的 `openssh`，以及 `code-cli`），以及 App 與字型的 cask | 啟用時絕不升級或清理 Homebrew；審閱防護以允許清單核對每個 tap、formula 與 cask。被 Nix 取代的 Brew 版本會在 switch 之後解除安裝 |
| Git 與 delta | chezmoi 的 `~/.gitconfig` 與它下載的 delta 主題 | `modules/git.nix` 把共用的 Git 行為、以 HTTPS fetch（私有 repository 使用 gh 登入）並以 SSH push 的設定，以及 delta 寫入 `~/.config/git/config`，主題來自套件化的 delta 發布版本。啟用時若 rbw 已解鎖，從 Vaultwarden 項目 `git-identity/<profile>` 把身分產生到 `~/.config/git/identity`，否則從被 Git 忽略的 `config/local.env` 產生；`just local-settings` 可重新執行 | 身分絕不進入這個公開 repository 或 Nix store。Commit 預設不簽署；個別 repository 可用 `git config commit.gpgsign true` 自行啟用，並使用已設定的簽署金鑰。`~/.gitconfig` 仍是一般的使用者可寫檔案，供 `git config --global` 使用；Linux 的 chezmoi 仍產生完整檔案 |
| SMB 掛載 | chezmoi 的 `data.mount`，密碼放在共享 URL 中，由 darwin 的 post-bootstrap 腳本掛載 | 被 Git 忽略的 `config/local.env` 中的 `SMB_MOUNTS`（不含使用者或密碼），以及 Vaultwarden 登入項目 `smb/<profile>`，或 `SMB_LOGINS` 為個別伺服器指定的登入項目；啟用時與 `just mount` 會掛載尚未掛載的共享 | 每次啟用時也會在本機設定之後執行；vault 未解鎖、伺服器無法連線（檢查 3 秒）或掛載失敗都只會警告，登入時不會掛載任何共享。密碼會放在 URL 中傳給 `mount_smbfs`，執行期間你自己的程序看得到 |
| 各主機的 agent 檔案 | `config/agents/local/`，手動在 Mac 之間複製 | Vaultwarden 安全筆記 `agentic-environment/agents-local/<host>`，每個檔案一個附件，透過 Bitwarden CLI 存取 | `just agents-backup <host>`／`just agents-restore <host>`；沒有 `--force` 時，還原絕不取代已變更的檔案。缺少該資料夾時，bootstrap 會提議還原 |
| Orca 任務工作區 | Agentic-Workflow Orca 專案未納入版本控制的 setup 腳本 | `scripts/orca-workspace-setup.py` 寫入任務資料夾根目錄的 `CLAUDE.md`（import）、`AGENTS.md`（為 Codex 與 agy 內嵌各成員的規則）與 `.claude/settings.json`（各成員的 hook，以及所有任務工作區共用的一個 Claude 記憶資料夾） | Home Manager 把它安裝為 `orca-workspace-setup` 指令，專案中經核准的 `orca.yaml` 以 `scripts.setup: orca-workspace-setup` 執行它（Settings → Projects（專案）→ Agentic-Workflow → Hooks and cleanup（掛鉤與清理））。每台已啟用的機器上指令名稱都相同，因此共用的 `orca.yaml` 不含 checkout 路徑；它執行的是已啟用的版本，不是 checkout 目前的分支。重新執行會更新它寫過的檔案（雜湊記錄在 `.orca-workspace-setup.json`）；有人編輯過的檔案絕不會被取代。只有 Claude Code 有根目錄 hook：在根目錄的 Codex 或 agy session 不會執行成員的防護，因此請在成員目錄內 commit。當 `AGENTS.md` 超過 agy 的 24,000 位元組上限時會印出警告 |
| Orca 設定 | 無；在 Orca 中手動設定 | `config/orca/<profile>.json`，以 `just orca-snapshot` 取得的 Orca 偏好快照 | Orca 把偏好存在自己的資料庫，沒有 CLI，因此沒有任何程式寫入它們。啟用時會回報差異；`just orca-review` 以 diff 顯示差異，並逐項匯入 Orca 的值，或指出要在 Orca 的 Settings（Cmd+,）中變更哪個設定；有差異時 `just check-orca` 以 1 結束。帳號、cookie、環境變數、這台機器的路徑與 Orca 的內部紀錄都不納入 |
| 遠端主機（Rex 與 Orca） | 在各 App 中手動加入 | 被 Git 忽略的 `config/local.env` 中，以 `REMOTE_HOSTS` 宣告其他機器；各 App 保留自己的清單 | `just check-remote-hosts` 比對兩個 App，缺少機器或其 Rex 位址不同時以 1 結束；無法連線的機器只會回報。`just remote-hosts` 把缺少的主機加入 Rex，並印出 Orca 的配對步驟。啟用時不會執行任何相關動作，兩個指令也都不會變更或移除既有主機。Rex 的 Tailscale 登入與 Orca 的存取連結由擁有者與 App 管理 |
| Hammerspoon | chezmoi 的 `~/.hammerspoon/init.lua` | Home Manager 連結 `config/hammerspoon/init.lua`；nix-darwin 安裝 cask | `Spoons/` 仍未納管 |
| Neovim | chezmoi 的 `~/.config/nvim` | Home Manager 把 `~/.config/nvim` 連結到 checkout 的 `config/nvim`，因此編輯內容與 `lazy-lock.json` 的更新都會進入 Git。AstroNvim v6 加上 `lua/community.lua` 中的 pack；Nix pack 的 `nixd`、`nixfmt`、`statix` 與 `deadnix` 來自 Home Manager | 可直接編輯並立即生效；外掛與 Mason 工具留在 `~/.local/share/nvim`。執行 `:Lazy update` 後請 commit `lazy-lock.json` |
| Zed | chezmoi 範本，權杖來自 `chezmoi.toml` | `config/agents/zed-settings.json` 的受保護複本；`{{vault:zed/github_token}}` 與 `{{vault:zed/context7_api_key}}` 於啟用時從 Vaultwarden 項目 `zed/<profile>` 填入 | Vault 未解鎖時，檔案維持不變。Diff 會遮蔽機密；若機密有變更，則拒絕匯入 |
| VS Code | chezmoi 的 `modify_settings.json` 格式化工具合併 | `scripts/vscode-settings.py` 於啟用時把 `config/vscode/settings.json` 合併到 VS Code 的 Default 與 Baseline profile（macOS） | 只變更格式化工具的鍵；其他設定仍由使用者管理 |
| SSH | chezmoi 的 `~/.config/ssh`（config、known_hosts、allowed_signers）、`~/.ssh` 連結，以及 `~/.env.zsh` 中的 agent | `modules/ssh.nix` 寫入 `~/.ssh/config`（包含 `~/.ssh/config.local`）；nix-darwin 把 GitHub 主機金鑰寫入 `/etc/ssh/ssh_known_hosts`；本機設定寫入 `config.local`、`allowed_signers` 與 agent 金鑰清單；zshrc 執行共用的 agent | `known_hosts` 仍可由使用者寫入。YubiKey 金鑰以 `just yubikey-keys`（`ssh-keygen -K`）下載，bootstrap 也會提供這個選項。除了 `SMB_LOGINS` 可指定的既有登入項目外，每個 vault 項目都只屬於一個設定檔（`<item>/<profile>`），絕不共用。Linux 的 chezmoi 保留它的檔案 |

MacBook Air 的設定檔（profile）`shangkuei-air`（原名 `laptop`，清冊 ID `laptop-01`）使用實際查得的 `shangkuei`／`aarch64-darwin`。Mac Studio 的設定檔 `shangkuei-studio`（清冊 ID `mac-studio-01`）使用 2026-12-22 在該機實際查得的 `shangkuei`／`aarch64-darwin`，並從當天起在該機使用；尚未在全新的機器上完整重現。

Nix 輸入固定在 `flake.lock`；由 `just update` 更新。每次系統變更都會針對當時啟用中的狀態建置、審閱並啟用（`just build`、`just review`、`just activate`）；只改文件的 commit 不需要啟用。

自 2026-12-21 起，chezmoi 在 macOS 上不再管理任何檔案；Linux 與 Windows 仍使用它。見 [chezmoi 到 Nix 的遷移計畫](../../agentic-environment-context/docs/chezmoi-to-nix-migration.zh.md)。

Herdr App／Core、Herdr TUI 工作台、Ghostty 與 Infinitary 已於 2026-12-21 退役，由 Orca 取代。Rex 於同日退役，並於 2026-12-22 恢復使用，用於 Orca 專案以外的終端機工作。Gemini CLI 已不再安裝；它的 `~/.gemini/settings.json`（三個 `uvx` MCP 伺服器）自 2026-12-22 起不再納管。Antigravity CLI 保留 `~/.gemini/GEMINI.md` 與它在 `~/.gemini` 下自己的檔案。它們先前的資料列保留在 Git 歷史中。
