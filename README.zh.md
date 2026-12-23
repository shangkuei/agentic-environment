<!-- source-sha256: 6e3c4bbc4e4efcf494404734a5a8a226387be361f892f102520a076337e08db5 -->

# 個人 Agent 環境實作

[English](README.md)

本儲存庫保存個人 agent 環境的可執行設定、初始安裝流程和檢查。已核定的設計與驗收條件見同層的[背景儲存庫](../agentic-environment-context/README.zh.md)，即時進度由目前使用的規劃追蹤系統管理。

## 日常指令

確認 PATH 上有 `just` 後，執行 `just` 查看指令清單。用 `just test` 跑離線測試，`just versions` 比對目前 Mac 與 repo 固定的版本，再依需要用 `just build`、`just review`、`just activate` 建置、審閱並啟用這台 Mac 的設定檔（profile；`AGENTIC_ENVIRONMENT_PROFILE`，例如 `shangkuei-air`；第一次啟用前請明確指定），每個指令都會逐步顯示進度。

PR 事件會讓 GitHub Actions 對該 PR 確切的 head 提交執行 **PR tests / Offline tests**。託管工作在無特權、隔離網路的 Linux 容器內執行 `just test`，使用唯讀的原始碼與可丟棄的測試暫存空間。新工作流程可在加入它的 PR 上執行，但不會替已開啟的 PR 補跑。既有 PR 必須有新的合格事件，且該事件產生的 PR 合併 ref 包含工作流程，才可能啟動測試。

用 `just update` 把 nixpkgs、nix-darwin 與 Home Manager 移到各自發布分支的最新 commit，建置並列出套件變更；commit 後再執行 `just review`。用 `just check-updates` 取得上游更新報告，`just check-updates --last` 查看上次每週巡檢的結果。在已設定的 Mac 上，滿七天後首次開啟的互動式 zsh 會在背景啟動巡檢。可處理的結果有變化時，後續開啟的 shell 會顯示簡短提示；若 Nix 輸入有新版本，也會一併提示執行 `just update`。選定的 Homebrew 工具會直接查詢公開的套件目錄（catalog），範圍較廣的 Homebrew 清單則使用本機的套件目錄資料。

## 目前的工具方向

Orca 是 agent 工作環境，agent 使用 Claude Code、Codex 和 Antigravity CLI（`agy`），Neovim 作為終端機 IDE，VS Code 作為桌面 IDE。Rex 是 Orca 專案以外工作用的終端機。Herdr App／Core、它的 TUI 工作台、Ghostty 和 Infinitary 已於 2026-12-21 退役；先前的紀錄保留在 Git 歷史和背景儲存庫。

## Agent 設定

[`config/agents/`](config/agents/README.zh.md) 保存所有 agent 共用的全域指示，並列出全機的指示、設定和 hook 檔案。Home Manager 連結 engineering-skills 的 agent 和 skill，並在啟用時把上述指示、設定和 hook 檔案寫成受保護的複本。switch 前執行 `just agents-review`，逐一查看差異並決定寫入、跳過或匯入；`just check-agents` 回報目前狀態。

個人設定不進這個公開 repository。啟用時若 `rbw` 已解鎖，會從這個設定檔的 Vaultwarden 項目 `git-identity/<profile>` 與 `ssh/<profile>` 寫入 Git 身分（`~/.config/git/identity`）、`allowed_signers`、`~/.ssh/config.local` 與 ssh-agent 金鑰清單；否則讀取被 Git 忽略的 `config/local.env`（範本見 `config/local.env.example`）。Vault 不是必要的：只有 `config/local.env` 也能運作。除了 `SMB_LOGINS` 可指定的既有登入項目外，其餘每個 vault 項目都只屬於一個設定檔，名稱為 `<item>/<profile>`（例如 `ssh/shangkuei-air`）；設定檔之間不共用這些項目，但值可以相同。Zed 權杖這類機密只來自 Vaultwarden，透過 `config/agents` 裡的 `{{vault:item/field}}` 佔位字串，從 `<item>/<profile>` 填入。想重新寫入但不執行 switch 時，可用 `just local-settings`；`just yubikey-keys` 會從 YubiKey 下載常駐 SSH 金鑰。啟用時（或平時執行 `just mount`）會用 Vaultwarden 的 `smb/<profile>` 登入項目，或 `SMB_LOGINS` 為個別伺服器指定的既有登入項目，掛載 `SMB_MOUNTS` 列出的 SMB 共享；出問題只會警告。被 Git 忽略的 `config/agents/local/` agent 檔案以主機為單位備份到 Vaultwarden：`just agents-backup <host>` 備份，`just agents-restore <host>` 還原。Orca 的偏好設定以每個設定檔一份快照存在 `config/orca/`。Orca 沒有設定用的 CLI，所以啟用時只回報差異；`just orca-review` 以 diff 顯示差異，並逐項讓你把 Orca 的值匯入快照，或告訴你在 Orca 的哪裡改成 repo 的值。

## 初始安裝與啟用 Nix

在新主機先安裝 Xcode Command Line Tools（`xcode-select --install`），把本儲存庫 clone 到 `~/dev/shangkuei/agentic-environment`，再於自己的終端機執行 [macOS 初始安裝](scripts/bootstrap-macos.sh)：

```sh
scripts/bootstrap-macos.sh shangkuei-air   # 這台 MacBook Air；或 shangkuei-studio（Mac Studio），或新的主機名稱
```

它會略過已完成的步驟，依序處理：Command Line Tools；以固定版本、核對雜湊的 `Homebrew.pkg` 安裝 Homebrew；以固定的 NixOS/nix-installer 2.35.4 安裝 Nix（不修改使用者的 shell profile）；`just build` 與 `just review`；由你以自己的 `sudo` 權限啟用；最後寫入個人設定（YubiKey 金鑰、Git 身分、SSH）。macOS 不再使用 chezmoi。若缺少被 Git 忽略的 `config/agents/local/`，它會提議從 Vaultwarden 還原這個設定檔的備份；若不還原，啟用時會略過那些檔案。本儲存庫與 agent 都不會取得密碼。

每個 `hosts/<name>.nix` 都是一個設定檔（profile）：flake 會建置該目錄下的所有檔案，新增機器或使用者不需修改 flake。若指定的名稱還沒有檔案，bootstrap 會以 `scripts/new-host.py` 依目前的使用者、家目錄與架構建立一份；請在你的 fork 中提交它。若 repository 不在 `~/dev/shangkuei/` 下，可在主機檔設定 `checkout` 與 `skillsCheckout`。[新設定檔操作手冊](docs/new-profile.zh.md)涵蓋完整的設定流程，包括 vault 項目、Orca 與檢查，並說明哪些步驟可由 agent 執行。

在非 NixOS 的 Linux 上，`scripts/bootstrap-linux.sh [host]`（預設 `linux`，建置為 `<host>-<arch>`）會在缺少 Nix 時安裝同一個固定版本，並切換到獨立的 Home Manager 設定，被取代的檔案保留為 `*.before-home-manager`。

建置腳本會先執行 `nix flake lock`，再建置所選系統，但不會切換過去。納入 Git 的 `flake.lock` 只有在與 `flake.nix` 的輸入不再相符時才會變動，而這些輸入由 `just update` 更新。先用 `just review shangkuei-air` 執行唯讀盤點，再執行 `just activate shangkuei-air`；它會先重新驗證審閱紀錄，再用 `sudo` 切換。初期模組刻意以 `nix.enable = false` 讓安裝器繼續管理 Nix 的版本、設定與 daemon。Mac Studio 的設定檔採用 2026-12-22 在該機實際查得的使用者名稱、家目錄與架構，並從當天起在該機使用；尚未在全新的機器上完整重現。首次啟用後，不要隨意調高 state version。

## 設定權責

- NixOS 安裝器管理已安裝的 Nix 版本、daemon、建置使用者及 `/etc/nix/nix.conf`；目前尚未交接。
- nix-darwin 管理已審閱的系統層，以及明確選定的桌面與系統偏好。
- Home Manager 管理使用者套件、zsh、Git、SSH、Hammerspoon、編輯器（Neovim、Zed、VS Code 格式化工具）、engineering-skills 的 agent 和 skill 連結，以及受保護的 agent 指示、設定和 hook 檔案。
- Homebrew 安裝 App、字型、`openssh` 與 `code-cli`；nix-darwin 宣告它們必須存在，啟用時不升級、不清理。Orca 來自它自己的 tap `stablyai/orca`。
- chezmoi：自 2026-12-21 起在 macOS 上不再管理任何檔案，仍服務 Linux 與 Windows。agent 憑證留在各自的 app。

詳細資料見[選定的桌面基線與檢查](docs/desktop-baseline.zh.md)、[權責表](docs/configuration-ownership.zh.md)及[已驗證的安裝來源](docs/bootstrap-sources.zh.md)。來源與結構決策仍記錄於[專案背景](../agentic-environment-context/docs/context.zh.md)、[Mac 規格](../agentic-environment-context/.scratch/macos-environment-baseline/spec.zh.md)與[驗收條件](../agentic-environment-context/docs/validation/phase-1.zh.md)。

規劃工具現有已上線的 Sites/D1 API，以及低相依的 Node CLI，位於獨立的原始碼 checkout。執行以下指令，安裝初始階段使用的使用者層級規劃 CLI：

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

安裝器建立 `~/.local/bin/agentic-plan` 符號連結，指向該 checkout 的可執行檔 `cli/plan.mjs`；相同目標可重複執行，遇到無關的檔案或連結則拒絕安裝。它需要 Node 22.16 以上，不會更改 PATH 或 shell 檔案，也不會讀取或寫入權杖。CLI 的服務授權保存在 macOS 的登入鑰匙圈（login Keychain），由規劃 CLI 管理。若 `~/.local/bin` 已在 PATH，可直接執行 `agentic-plan`。也可選用 `AGENTIC_PLAN_BIN_DIR` 明確指定其他使用者指令目錄。

使用這個指向原始碼 checkout 的符號連結，是初始安裝階段的權責選擇。規劃 repo 管理應用程式發布與更新，本 repo 管理安裝。日後若把套件或指令交接給 Home Manager，須先驗證受管指令，再明確退役這個連結，同時保留 Keychain 憑證與相同的 Site 來源（origin）。避免讓這個指令同時有兩個互相競爭的管理來源。Sites/D1 規劃資料庫已通過託管環境的驗收關卡，現在是設定中使用的即時進度追蹤系統；Git 仍管理已核定的規格與證據。
