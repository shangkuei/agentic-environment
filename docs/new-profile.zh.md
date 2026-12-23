<!-- source-sha256: 06c2c70cc57dc34315099c47f4210498fa18c79c3cb24e9c742e6b0f91e39724 -->

# 建立新的設定檔

[English](new-profile.md)

一個設定檔（profile）就是一個 `hosts/<name>.nix`：一台機器上的一個使用者。本頁是在新機器上建立設定檔的操作手冊，寫法讓 agent 可以引導擁有者完成。新的設定檔有自己的主機檔案與個人設定值，值可以與其他設定檔相同。但並非一切都各自獨立：每個 macOS 設定檔都以 `config/desktop/shared.nix` 的桌面預設值為基礎，兩個設定檔也可以在 `SMB_LOGINS` 指定同一個既有的 SMB 登入項目。

## Agent 與擁有者各自負責的事

| Agent 可以 | 只由擁有者執行 |
| --- | --- |
| 執行 `just new-host`、編輯並 commit 主機檔、執行 `just build` 與 `just review` | 任何需要 `sudo` 的操作，包括 `just activate` 與 bootstrap 的啟用步驟 |
| 說明每個步驟、執行唯讀檢查，並寫出 `bw` 指令供擁有者執行 | 解鎖 `rbw` 或 `bw`、輸入密碼、觸碰 YubiKey |
| 複製 `config/local.env.example`，並填入擁有者提供的值 | 建立或複製 Vaultwarden 項目、push 與 merge |

絕不讀取、印出或 commit 機密值。電子郵件地址、權杖，以及含有電子郵件地址的金鑰檔名，只放進 Vaultwarden 或被 Git 忽略的 `config/local.env`，絕不放進 repository 或 Nix store。覆寫或刪除任何東西前先詢問，並先備份。

## 步驟

1. **為設定檔命名。** 請擁有者提供簡短的名稱（`[a-z][a-z0-9-]*`，例如 `shangkuei-studio`）。設定檔名稱與機器名稱是分開的；重新命名機器不屬於這個流程。
2. **前置條件（macOS）。** 執行 `xcode-select --install`。把本儲存庫 clone 到 `~/dev/shangkuei/agentic-environment`，把 skills pack clone 到 `~/dev/shangkuei/developer-skills`；若使用其他路徑，請記下來供主機檔使用。
3. **主機檔。** `just new-host <name>` 會依目前的使用者、家目錄與架構寫出 `hosts/<name>.nix`。與擁有者一起檢查：
   - `inventoryId`：這台機器在背景儲存庫[硬體清冊](../../agentic-environment-context/docs/hardware.zh.md)中的 ID；預設為設定檔名稱。
   - `checkout` 與 `skillsCheckout`：只有 clone 在其他位置時才需要。
   - `desktopDefaults`：除非擁有者想要宣告偏好，否則留空；只記錄觀察到的值，絕不猜測（見[桌面基線](desktop-baseline.zh.md)）。

   Git 必須先追蹤這個檔案，Nix 才看得到它：請 commit 它。
4. **初始安裝。** 擁有者在自己的終端機執行 `scripts/bootstrap-macos.sh <name>`（Linux：`scripts/bootstrap-linux.sh <name>`）。它會安裝固定版本的 Homebrew 與 Nix，接著建置、審閱，並以擁有者的 `sudo` 權限啟用。Agent 可以事先執行 `just build <name>` 與 `just review <name>`，提早發現錯誤。
5. **個人設定值。** 為這個設定檔建立 Vaultwarden 項目，或依 `config/local.env.example` 填寫被 Git 忽略的 `config/local.env`（`just local-settings --ask` 會逐一詢問每個值，包括 `AGENT_PREFERENCES`，也就是這台機器選用的 agent 偏好）。除了 `SMB_LOGINS` 可指定的既有登入項目外，項目一律命名為 `<item>/<name>`：
   - `git-identity/<name>`：登入的使用者名稱是 Git 電子郵件地址；欄位為 `name`、`signing_key`、`allowed_signers`。
   - `ssh/<name>`：欄位為 `agent_keys`、`github_identity`，並可選用 `hosts`（以 ssh_config 語法撰寫的額外 `Host` 區塊，會附加到 `~/.ssh/config.local`）。
   - `zed/<name>`：欄位為 `github_token`、`context7_api_key`。
   - `agent-preferences/<name>`：欄位為 `preferences`，即選用的 agent 偏好（例如 `traditional-chinese ask-tool squash-merge`）。
   - `smb/<name>`：含 SMB 使用者與密碼的登入項目；共享寫在 `config/local.env` 的 `SMB_MOUNTS`。若各伺服器的密碼不同，改在同一個檔案的 `SMB_LOGINS` 為每台伺服器指定登入項目。

   若要沿用另一個設定檔的值，請提供 `bw get item <item>/<old>` → 修改名稱 → `bw create item` 的指令，由擁有者自行執行。之後 `just local-settings` 會寫入 Git 身分與 SSH 檔案。
6. **YubiKey。** `just yubikey-keys` 會把常駐 SSH 金鑰下載到 `~/.ssh`；由擁有者觸碰金鑰。
7. **Agent 本機檔案。** 若要沿用另一台主機的 `config/agents/local/`，執行 `just agents-restore <old-host>`（`--force` 會取代已變更的檔案，並保留 `*.before-restore`）。之後用 `just agents-backup <name>` 備份新主機。
8. **Orca（macOS）。** 先啟動一次 Orca。可以把另一個設定檔的快照複製到 `config/orca/<name>.json`，再用 `just orca-review` 處理每項差異；或用 `just orca-snapshot` 建立新的快照。請 commit 它。Agentic-Workflow 這類任務工作區專案會在自己的 `orca.yaml` 設定 `scripts.setup: orca-workspace-setup`；請在 Orca 中核准一次。
9. **遠端主機（macOS，選用）。** 若要從這台 Mac 控制另一台，並能反向控制，請在兩台都執行：
   - **Rex：** 擁有者在 Rex Settings > Server > Tailscale 登入，兩台使用同一個 Tailscale 帳號，tags 與 control server 留空。保持開啟「Limit access to your Tailscale account」。
   - **宣告：** 啟用能辨識 `REMOTE_HOSTS` 這個設定鍵的世代（generation）之後，在 `config/local.env` 把它設為另一台機器的名稱與它的 Rex Remote Address（Rex Settings > Server）。
   - **加入：** `just remote-hosts` 會把該主機加入 Rex，並印出 Orca 的配對步驟。由擁有者執行 Orca 配對，因為持有存取連結的人能以擁有者的身分執行指令；agent 絕不讀取或複製存取連結。

   若要在重新安裝的機器上復原，請重複這些步驟，再撤銷它舊的 Orca 存取權（`orca pair devices --environment local`、`orca pair revoke <id> --environment local`），並從 tailnet 移除它舊的 Rex 裝置。
10. **新的 shell。** 重新啟動 Orca 並開啟新的終端機，讓 `AGENTIC_ENVIRONMENT_PROFILE=<name>` 生效；在那之前請明確指定設定檔。

## 檢查

第一次啟用後執行，並把任何失敗回報給擁有者：

```sh
just check-agents      # agent 檔案與來源相符
just check-orca        # Orca 與 config/orca/<name>.json 相符（macOS）
just check-desktop     # 已宣告的桌面偏好
just mount             # SMB 共享（若有）
just check-remote-hosts  # Rex 與 Orca 認得其他機器（若有）
```

Linux 設定檔只包含 shell、編輯器、Git、SSH 與個人設定值；agent 檔案、Orca、SMB 與桌面偏好僅適用於 macOS。
