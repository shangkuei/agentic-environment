<!-- source-sha256: abc48221d4c2b52c6cbd9d3d34835c7c084c110eeac8a2fe63754103df2c632b -->

# 個人 Agent 環境實作

[English](README.md)

本儲存庫保存個人 agent 環境的可執行設定、初始安裝流程和檢查。已核定的設計與驗收條件見同層的[背景儲存庫](../agentic-environment-context/README.zh.md)，即時進度由規劃系統管理。

## 日常指令

確認 PATH 上有 `just` 後，執行 `just` 查看指令清單。用 `just test` 跑離線測試，`just versions` 核對目前 Mac 與 repo 的版本，再依需要用 `just build laptop` 建置及 `just review laptop` 審閱啟用候選版本。

用 `just check-updates` 即時查詢上游版本，`just check-updates --last` 查看上次每週巡檢。這台 Mac 每隔七天會在首次開啟互動式 zsh 時於背景巡檢。可處理的結果有變化時，後續開啟的 shell 會顯示一行提示。主要 Homebrew 工具直接查公開目錄，整體 Homebrew 清單使用本機目錄。

## 工具方向

Orca 是 agent 工作環境，agent 使用 Claude Code、Codex 和 Antigravity CLI（`agy`），Neovim 作為終端機 IDE，VS Code 作為桌面 IDE。Herdr App／Core、它的 TUI 工作台、Ghostty、Rex 和 Infinitary 已於 2026-12-21 退役；先前的證據保留在 Git 歷史和 context repo。

## Agent 設定

[`config/agents/`](config/agents/README.md) 保存所有 agent 共用的全域指示，並列出全機的指示、設定和 hook 檔案。Home Manager 連結 engineering-skills 的 agent 和 skill，並在啟用時以受保護的複本寫入這些檔案。switch 前執行 `just agents-review`，逐一查看差異並決定寫入、跳過或收回；`just check-agents` 回報目前狀態。

## 初始安裝與啟用 Nix

筆電在初次啟用、PATH 修正及桌面設定啟用後運行 `2bb7097…`。使用者 shell 已完成精準修正。安裝器與歷史交接紀錄只在各自適用的狀態使用。shell 修正提交為 `a434ab6…`，依 2026-11-23 的選擇使用未簽署本機提交，無需 sudo。 [實際 shell 相容性紀錄](docs/shell-path-compatibility.md)

在新主機的終端機執行[初始安裝精靈](scripts/bootstrap-nix-macos.sh)：

```sh
scripts/bootstrap-nix-macos.sh
```

先審閱固定版本的安裝器及影響範圍，再把密碼直接交給 `sudo`，確認官方安裝計畫，最後驗證 Nix。安裝器固定為 NixOS/nix-installer 2.35.4，且核對發布雜湊。它建立 Nix store、建置使用者與 daemon，保留解除安裝紀錄，停用修改使用者 profile。此流程的範圍為 Nix 安裝及驗證，系統配置另行啟用。

完成上述人工步驟後：

```sh
just build laptop
```

建置腳本用 Nix 產生實際的 `flake.lock` 並建置所選系統，啟用是後續步驟。先用 `just review laptop` 執行唯讀盤點，再依[審閱後的啟用流程](docs/nix-activation-plan.md)操作。初期模組以 `nix.enable = false` 保留安裝器管理 Nix 版本、配置與 daemon。Mac Studio profile 屬預定配置，使用前須實查帳號、家目錄、作業系統、存取權及專屬差異。首次啟用後調整 state version 須審慎驗證。

## 設定權責

- NixOS 安裝器管理 Nix 版本、daemon、建置使用者及 `/etc/nix/nix.conf`。
- nix-darwin 管理已審閱的系統層，以及明確選定的桌面與系統偏好。
- Home Manager 管理使用者套件、engineering-skills 的 agent 和 skill 連結，以及受保護的 agent 指示、設定和 hook 檔案。
- Homebrew 安裝 Codex、Claude、Claude Code 和 Antigravity CLI；nix-darwin 宣告它們必須存在，啟用時不升級、不清理。Orca 沒有 cask，維持由它自己的安裝程式管理。
- 既有 chezmoi 或使用者來源管理目前的 shell、Hammerspoon、其他 Homebrew 套件及更新、VS Code 與 agent 憑證，逐項確認後再交接。

詳細資料見[桌面基線與檢查](docs/desktop-baseline.md)、[權責表](docs/configuration-ownership.md)、[已驗證的安裝來源](docs/bootstrap-sources.md)及[首次執行證據](docs/macos-start-evidence.md)。來源與結構決策見[專案背景](../agentic-environment-context/docs/context.zh.md)、[Mac 規格](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md)與[驗收條件](../agentic-environment-context/docs/validation/phase-1.md)。

規劃工具在獨立 checkout 提供已上線的 Sites/D1 API 及低相依的 Node CLI。安裝使用者層級的指令：

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

安裝器建立 `~/.local/bin/agentic-plan` 符號連結，指向該 checkout 的 `cli/plan.mjs`。相同目標可重複執行，若遇到無關的檔案或連結會停止。需要 Node 22.16 以上。它只設定連結，PATH、shell 與服務憑證各由其現行來源管理。CLI 的服務授權使用 macOS 登入 Keychain。若 `~/.local/bin` 已在 PATH，可直接執行 `agentic-plan`，也可用 `AGENTIC_PLAN_BIN_DIR` 指定其他使用者命令目錄。

目前使用原始碼 checkout 的符號連結作為初始安裝方式。規劃 repo 管理應用程式發布與更新，本 repo 管理安裝。日後交由 Home Manager 時，須先驗證受管命令、保留 Keychain 憑證及站點來源，再退役連結，使指令只有一個管理來源。Sites/D1 已通過託管上線驗收並管理即時工作，Git 管理核定規格與證據。
