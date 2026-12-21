<!-- source-sha256: 6cea9807e92b91d2ad85d56161352368669cb2b6bf7f2d1e41629ff40c6896ed -->

# 個人 Agent 環境實作

[English](README.md)

本儲存庫保存個人 agent 環境的可執行設定、初始安裝流程和檢查。已核定的設計與驗收條件見同層的[背景儲存庫](../agentic-environment-context/README.zh.md)，即時進度由規劃系統管理。

## 日常指令

確認 PATH 上有 `just` 後，執行 `just` 查看指令清單。用 `just test` 跑離線測試，`just versions` 核對目前 Mac 與 repo 的版本，再依需要用 `just build`、`just review`、`just activate` 建置、審閱並啟用這台 Mac 的設定檔（`AGENTIC_ENVIRONMENT_PROFILE`，例如 `shangkuei-air`；第一次啟用前請明確指定），每個指令都會逐步顯示進度。

PR 事件會讓 GitHub Actions 對該 PR 的 head 提交執行 **PR tests / Offline tests**。託管工作在無特權、隔離外部網路的 Linux 容器內執行 `just test`，使用唯讀的原始碼與可丟棄的測試暫存空間。新工作流程可在加入它的 PR 上執行，但不會替已開啟的 PR 補跑。既有 PR 必須有新的合格事件，且該事件產生的 PR 合併 ref 包含工作流程，才可能啟動測試。

用 `just update` 把 nixpkgs、nix-darwin 與 Home Manager 移到各自發布分支的最新 commit，建置並列出套件變更；commit 後再執行 `just review`。用 `just check-updates` 即時查詢上游版本，`just check-updates --last` 查看上次每週巡檢。這台 Mac 每隔七天會在首次開啟互動式 zsh 時於背景巡檢。可處理的結果有變化時，後續開啟的 shell 會顯示一行提示；Nix 輸入有新版本時會提示執行 `just update`。主要 Homebrew 工具直接查公開目錄，整體 Homebrew 清單使用本機目錄。

## 離線版本預覽

[v1 版本契約](docs/release-contract.md)僅以明示資料預覽候選 profile 與比較版本，不讀取機器狀態，也不變更設定。它不授權啟用或遷移日常檔案。

## 工具方向

Orca 是 agent 工作環境，agent 使用 Claude Code、Codex 和 Antigravity CLI（`agy`），Neovim 作為終端機 IDE，VS Code 作為桌面 IDE。Herdr App／Core、它的 TUI 工作台、Ghostty、Rex 和 Infinitary 已於 2026-12-21 退役；先前的證據保留在 Git 歷史和 context repo。

## Agent 設定

[`config/agents/`](config/agents/README.md) 保存所有 agent 共用的全域指示，並列出全機的指示、設定和 hook 檔案。Home Manager 連結 engineering-skills 的 agent 和 skill，並在啟用時以受保護的複本寫入這些檔案。switch 前執行 `just agents-review`，逐一查看差異並決定寫入、跳過或收回；`just check-agents` 回報目前狀態。

個人設定不進這個公開 repository。啟用時若 `rbw` 已解鎖，會從這個設定檔的 Vaultwarden 項目 `git-identity/<profile>` 與 `ssh/<profile>` 寫入 Git 身分（`~/.config/git/identity`）、`allowed_signers`、`~/.ssh/config.local` 與 ssh-agent 金鑰清單；否則讀取被 Git 忽略的 `config/local.env`（範本見 `config/local.env.example`）。Vault 不是必要的：只有 `config/local.env` 也能運作。每個 vault 項目只屬於一個設定檔，名稱為 `<item>/<profile>`（例如 `ssh/shangkuei-air`）；設定檔之間不共用項目，但值可以相同。Zed 權杖這類機密只來自 Vaultwarden，透過 `config/agents` 裡的 `{{vault:item/field}}` 佔位字串，從 `<item>/<profile>` 填入。不需 switch 時可執行 `just local-settings` 重新寫入；`just yubikey-keys` 會從 YubiKey 下載常駐 SSH 金鑰。啟用時（或平時執行 `just mount`）會用 Vaultwarden 的 `smb/<profile>` 登入項目掛載 `SMB_MOUNTS` 列出的 SMB 共享；出問題只會警告。被 Git 忽略的 `config/agents/local/` agent 檔案以主機為單位備份到 Vaultwarden：`just agents-backup <host>` 備份，`just agents-restore <host>` 還原。Orca 的偏好設定以每個設定檔一份快照存在 `config/orca/`。Orca 沒有設定用的 CLI，所以啟用時只回報差異；`just orca-review` 以 diff 顯示差異，並逐項讓你把 Orca 的值匯入快照，或告訴你在 Orca 的哪裡改成 repo 的值。

## 初始安裝與啟用 Nix

筆電在初次啟用、PATH 修正及桌面設定啟用後運行 `2bb7097…`。使用者 shell 已完成精準修正。安裝器與歷史交接紀錄只在各自適用的狀態使用。shell 修正提交為 `a434ab6…`，依 2026-11-23 的選擇使用未簽署本機提交，無需 sudo。 [實際 shell 相容性紀錄](docs/shell-path-compatibility.md)

在新主機先安裝 Xcode Command Line Tools（`xcode-select --install`），把本儲存庫 clone 到 `~/dev/shangkuei/agentic-environment`，再於自己的終端機執行 [macOS 初始安裝](scripts/bootstrap-macos.sh)：

```sh
scripts/bootstrap-macos.sh shangkuei-air   # 這台 MacBook Air；或 mac-studio，或新的主機名稱
```

它會略過已完成的步驟，依序處理：Command Line Tools；以固定版本、核對雜湊的 `Homebrew.pkg` 安裝 Homebrew；以固定的 NixOS/nix-installer 2.35.4 安裝 Nix（停用修改使用者 profile）；`just build` 與 `just review`；由你自己的 `sudo` 啟用；最後寫入個人設定（YubiKey 金鑰、Git 身分、SSH）。macOS 不再使用 chezmoi。若缺少被 Git 忽略的 `config/agents/local/`，它會提議從 Vaultwarden 還原這個設定檔的備份；否則啟用時會略過那些檔案。本儲存庫與 agent 都不會取得密碼。

每個 `hosts/<name>.nix` 都是一個設定檔：flake 會建置該目錄下的所有檔案，新增機器或使用者不需修改 flake。若指定的名稱還沒有檔案，bootstrap 會以 `scripts/new-host.py` 依目前的使用者、家目錄與架構建立一份；請在你的 fork 中提交它。若 repository 不在 `~/dev/shangkuei/` 下，可在主機檔設定 `checkout` 與 `skillsCheckout`。[新設定檔操作手冊](docs/new-profile.md)涵蓋完整的設定流程，包括 vault 項目、Orca 與檢查，並說明哪些步驟可由 agent 執行。

在非 NixOS 的 Linux 上，`scripts/bootstrap-linux.sh [host]`（預設 `linux`，建置為 `<host>-<arch>`）會在缺少時安裝同一版 Nix，並切換到獨立的 Home Manager 設定，被取代的檔案保留為 `*.before-home-manager`。

建置腳本用 Nix 產生實際的 `flake.lock` 並建置所選系統，啟用是後續步驟。先用 `just review shangkuei-air` 執行唯讀盤點，再依[審閱後的啟用流程](docs/nix-activation-plan.md)操作。初期模組以 `nix.enable = false` 保留安裝器管理 Nix 版本、配置與 daemon。Mac Studio profile 屬預定配置，使用前須實查帳號、家目錄、作業系統、存取權及專屬差異。首次啟用後調整 state version 須審慎驗證。

## 設定權責

- NixOS 安裝器管理 Nix 版本、daemon、建置使用者及 `/etc/nix/nix.conf`。
- nix-darwin 管理已審閱的系統層，以及明確選定的桌面與系統偏好。
- Home Manager 管理使用者套件、zsh、Git、SSH、Hammerspoon、編輯器（Neovim、Zed、VS Code 格式化工具）、engineering-skills 的 agent 和 skill 連結，以及受保護的 agent 指示、設定和 hook 檔案。
- Homebrew 安裝 App、字型、`openssh` 與 `code-cli`；nix-darwin 宣告它們必須存在，啟用時不升級、不清理。Orca 沒有 cask，維持由它自己的安裝程式管理。
- chezmoi：自 2026-12-21 起在 macOS 上不再管理任何檔案，仍服務 Linux 與 Windows。agent 憑證留在各自的 app。

詳細資料見[桌面基線與檢查](docs/desktop-baseline.md)、[權責表](docs/configuration-ownership.md)、[已驗證的安裝來源](docs/bootstrap-sources.md)及[首次執行證據](docs/macos-start-evidence.md)。來源與結構決策見[專案背景](../agentic-environment-context/docs/context.zh.md)、[Mac 規格](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md)與[驗收條件](../agentic-environment-context/docs/validation/phase-1.md)。

規劃工具在獨立 checkout 提供已上線的 Sites/D1 API 及低相依的 Node CLI。安裝使用者層級的指令：

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

安裝器建立 `~/.local/bin/agentic-plan` 符號連結，指向該 checkout 的 `cli/plan.mjs`。相同目標可重複執行，若遇到無關的檔案或連結會停止。需要 Node 22.16 以上。它只設定連結，PATH、shell 與服務憑證各由其現行來源管理。CLI 的服務授權使用 macOS 登入 Keychain。若 `~/.local/bin` 已在 PATH，可直接執行 `agentic-plan`，也可用 `AGENTIC_PLAN_BIN_DIR` 指定其他使用者命令目錄。

目前使用原始碼 checkout 的符號連結作為初始安裝方式。規劃 repo 管理應用程式發布與更新，本 repo 管理安裝。日後交由 Home Manager 時，須先驗證受管命令、保留 Keychain 憑證及站點來源，再退役連結，使指令只有一個管理來源。Sites/D1 已通過託管上線驗收並管理即時工作，Git 管理核定規格與證據。
