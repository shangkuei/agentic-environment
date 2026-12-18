<!-- source-sha256: 673076a4d9a022d14a8136b58e967e7285e24c85f0f4f08ed08eb537531c079f -->

# 個人 Agent 環境實作

[English](README.md)

本儲存庫保存個人 agent 環境的可執行設定、初始安裝流程和檢查。已核定的設計與驗收條件見同層的[背景儲存庫](../agentic-environment-context/README.zh.md)，即時進度由規劃系統管理。

## 日常指令

確認 PATH 上有 `just` 後，執行 `just` 查看指令清單。用 `just test` 跑離線測試，`just versions` 核對目前 Mac 與 repo 的版本，再依需要用 `just build laptop` 建置及 `just review laptop` 審閱啟用候選版本。

PR 事件會讓 GitHub Actions 對該 PR 的 head 提交執行 **PR tests / Offline tests**。託管工作在無特權、隔離外部網路的 Linux 容器內執行 `just test`，使用唯讀的原始碼與可丟棄的測試暫存空間。新工作流程可在加入它的 PR 上執行，但不會替已開啟的 PR 補跑。既有 PR 必須有新的合格事件，且該事件產生的 PR 合併 ref 包含工作流程，才可能啟動測試。

用 `just check-updates` 即時查詢上游版本，`just check-updates --last` 查看上次每週巡檢。這台 Mac 每隔七天會在首次開啟互動式 zsh 時於背景巡檢。可處理的結果有變化時，後續開啟的 shell 會顯示一行提示。主要 Homebrew 工具直接查公開目錄，整體 Homebrew 清單使用本機目錄。

## 離線版本預覽

[v1 版本契約](docs/release-contract.md)僅以明示資料預覽候選 profile 與比較版本，不讀取機器狀態，也不變更設定。它不授權啟用或遷移日常檔案。

## 工具方向

擁有者選定 Herdr App 搭配獨立的 herdr-core／`hc` 作為 agent 工作環境，Ghostty 作為終端機，Neovim 作為終端機 IDE，VS Code 作為桌面 IDE。[App／CLI 試驗與權責紀錄](docs/herdr-app-adoption.md)連到核定規格、同一個 agent 的實測證據，以及受管安裝和編輯器基線的後續工作。[已簽署的 App／Core 基線](docs/herdr-baseline.md)固定可重建的產物，界定供應商執行環境及原生生命週期的權責。新的系統啟用須依審閱後的交接執行。下方 TUI 工作流程是已通過驗收的歷史基線。編輯器配置的安裝與遷移有獨立工作。

## 已開始的 macOS 工作

本儲存庫已有固定版本的 nix-darwin 與 Home Manager 來源、筆電及預定的 Mac Studio profile、以雜湊驗證的 Herdr TUI 初始安裝、獨立啟動的 Ghostty／Herdr 配置，以及隔離的代表性 Codex 任務。macOS 和 Sites 規劃服務並行。

此處記錄的筆電驗收版本是 `2bb7097d0c29ef83c715a178d67025f0838cedc2`。當時已驗證安裝器管理的 Nix 2.35.4 與 daemon、系統和 Home Manager 連結、實際 shell 命令，以及 15 項選定桌面偏好的值與型別。使用者確認桌面行為符合原有習慣。當時的 chezmoi shell 修正保留工具順序並停用 tmux 自動啟動，仍可手動開啟 tmux 或使用既有工作階段。後續變更見[最新觀察](../agentic-environment-context/docs/current-state.zh.md)。

用獨立版本化 profile 啟動前景 Ghostty 工作台後，曾進入受管 Herdr 的一般 zsh 面板，且當時未啟動 tmux。同一面板中的新 Codex 任務通過五項受保護測試，並返回原 shell。擁有者目視確認該具名工作台顯示預期的 Herdr。已驗收的是上述筆電範圍。Mac Studio 調查與重現、日常設定交接及完整兩台 Mac 驗收仍各自處理。後續啟動器及文件提交未切換已啟用的 Nix 版本。

## 執行已準備的流程

在這個 checkout 執行：

```sh
just bootstrap-herdr-tui
just check-mac --bootstrap-only
just workbench
```

啟動器開啟獨立的前景 Ghostty，停用預設配置載入，使用每次有不同標題的版本化 profile 副本和具名 Herdr 工作階段。它確認 Ghostty 進入、Herdr 執行檔與工作階段相符、一般 zsh 面板具有真實 TTY 且無 TMUX 後，才回傳 `WORKBENCH_READY`。背景啟動會被拒絕，等待逾時會保留紀錄供診斷。日常 Ghostty 配置繼續由 chezmoi 管理。執行用副本和紀錄放在已忽略的 `.runs/`，初始安裝的執行檔放在 `.bootstrap/`。啟動器優先使用 PATH 上的受管 `herdr`，其次用固定版本的初始安裝執行檔。

執行代表性的真實 agent 任務：

```sh
just workbench --acceptance
```

流程從 `fixtures/title-normalization` 複製隔離的 Git 測試案例。Codex 在真實 Herdr 面板中實作指定函式，再執行既有五項檢查。runner 記錄起始及最終結束碼，並核對測試檔。此流程須在 Herdr 中執行。`--acceptance` 先驗證普通面板已準備，再送出任務並回報 `TASK_SUBMITTED`。完成結果另記在 `task-result.json`。每次執行有一份任務紀錄，普通 shell 保持可用。目視驗收另行記錄。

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
- Home Manager 管理初始使用者套件、專用驗證目標，以及候選版本啟用後不可變的 App／Core 重建與程式 profile。
- Herdr 的簽署供應商安裝與更新流程管理 App／Core 執行檔及原生按需生命週期。 [基線操作](docs/herdr-baseline.md)
- Homebrew 負責 Codex。候選 nix-darwin 宣告要求 cask 存在，啟用時停用升級和清理。
- 既有 chezmoi 或使用者來源管理目前的 shell、日常 Ghostty、Hammerspoon、其他 Homebrew 套件及更新、VS Code 與 agent 憑證，逐項確認後再交接。

詳細資料見[桌面基線與檢查](docs/desktop-baseline.md)、[權責表](docs/configuration-ownership.md)、[已驗證的安裝來源](docs/bootstrap-sources.md)及[首次執行證據](docs/macos-start-evidence.md)。來源與結構決策見[專案背景](../agentic-environment-context/docs/context.zh.md)、[Mac 規格](../agentic-environment-context/.scratch/macos-environment-baseline/spec.md)與[驗收條件](../agentic-environment-context/docs/validation/phase-1.md)。

規劃工具在獨立 checkout 提供已上線的 Sites/D1 API 及低相依的 Node CLI。安裝使用者層級的指令：

```sh
just install-planning-cli "/Users/shangkuei/Documents/ChatGPT/AI Agent Workflow Setup/sites/agentic-environment-atlas"
~/.local/bin/agentic-plan --help
~/.local/bin/agentic-plan --actor codex-mac-setup read planning-cli
```

安裝器建立 `~/.local/bin/agentic-plan` 符號連結，指向該 checkout 的 `cli/plan.mjs`。相同目標可重複執行，若遇到無關的檔案或連結會停止。需要 Node 22.16 以上。它只設定連結，PATH、shell 與服務憑證各由其現行來源管理。CLI 的服務授權使用 macOS 登入 Keychain。若 `~/.local/bin` 已在 PATH，可直接執行 `agentic-plan`，也可用 `AGENTIC_PLAN_BIN_DIR` 指定其他使用者命令目錄。

目前使用原始碼 checkout 的符號連結作為初始安裝方式。規劃 repo 管理應用程式發布與更新，本 repo 管理安裝。日後交由 Home Manager 時，須先驗證受管命令、保留 Keychain 憑證及站點來源，再退役連結，使指令只有一個管理來源。Sites/D1 已通過託管上線驗收並管理即時工作，Git 管理核定規格與證據。
