<!-- source-sha256: c200c6452aa74aa02c601f18ff9524f03f29e677d4c2f77a1f8759eff10addcb -->

# Agent 指示、設定與 hook

[English](README.md)

`targets.json` 列出每個全機的 agent 檔案，以及組成該檔案的各個部分。`preferences.md` 由 Claude Code、Codex 與 Antigravity 共用；`claude-tail.md` 加上 Claude 專屬段落。選用的偏好放在 `preferences/<name>.md`（`traditional-chinese`、`ask-tool`、`squash-merge`）；每台機器在被 Git 忽略的 `config/local.env` 中以 `AGENT_PREFERENCES` 選擇，選到的偏好會依 `AGENT_PREFERENCES` 中列出的順序加在 `preferences.md` 之後。未知的名稱只會警告，不算錯誤；若無法解析 `config/local.env`，那些檔案會維持原樣。選用偏好後，檔案就由不只一個部分組成，因此 `just agents-review` 不再為它提供匯入選項。`zed-settings.json` 是 Zed 的設定，其中的 `{{vault:item/field}}` 佔位字串從 `<item>/<profile>` 讀取。Claude 段落的檔案不命名為 `claude.md`，因為 macOS 的檔名不分大小寫，Claude Code 會把它當成 `CLAUDE.md` 載入。

`local/` 被 Git 忽略，因為本儲存庫是公開的。它保存這台 Mac 的 Claude `settings.json`、Codex `hooks.json`，以及 agy 的 `settings.json` 與 `hooks.json`，包括 Orca 與 rex 的 hook。啟用時會從該主機的 checkout 讀取它（`hosts/<name>.nix` 的 `checkout`，預設為 `~/dev/shangkuei/agentic-environment`），所以在其他 checkout 工作時，請把它複製到那裡。每台主機把它備份到自己的 Vaultwarden 項目 `agentic-environment/agents-local/<host>`，每個檔案一個附件：變更檔案後執行 `just agents-backup <host>`，在新機器上執行 `just agents-restore <host>`（沒有 `--force` 就不會取代已變更的檔案）。兩者都使用 Bitwarden CLI；請先用 `export BW_SESSION="$(bw unlock --raw)"` 解鎖。

執行 `sudo darwin-rebuild switch` 前，先執行 `just agents-review`。它會先列出這台 Mac 選用的項目：`AGENT_PREFERENCES`、每個 agent 檔案的 hook 事件（依安裝者分組），以及 `~/.claude/skills` 與 `~/.agents/skills` 中的 skill（依來源分組：先是 Home Manager 從 `modules/agents.nix` 連結的數量，再列出由 Orca、rex、Claude App 或其他來源加入的名稱）。自上次寫入後有變更的檔案會以 diff 顯示；請選擇寫入、跳過或匯入。若是 JSON 檔案，diff 之後會列出 hook 不同的事件，並依安裝者（Orca、rex、其他）分組，例如 `rex: only on this Mac: SessionStart`。選擇仍適用於整個檔案：若要去掉某個安裝者的 hook，請用該 App 移除（例如 `rex skill remove`），再匯入。switch 會寫入沒有變更過的檔案，並執行雜湊仍相符的決定；其他檔案都維持原樣。`just check-agents` 回報目前狀態。規格：[全域 agent 設定](../../../agentic-environment-context/.scratch/global-agent-config/spec.zh.md)。
