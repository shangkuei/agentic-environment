<!-- source-sha256: 1ac949155d1f50c286332b961193fe81749ba6d6b797e82049bdbc22c87fbc4e -->

# 目前的桌面基線

[English](desktop-baseline.md)

擁有者於 2026-11-23 選擇保留目前的筆電使用習慣。在 macOS 27.2.1 上，以逐鍵的 `defaults read` 與 `read-type` 擷取允許清單中的 32 個鍵：15 個有儲存值，17 個未設定。沒有傾印任何偏好設定 domain。原始觀察紀錄為 `.runs/20261123T041901Z-desktop-observation/receipt.json`；納入版本控制的證據複本由背景儲存庫管理。

## 宣告的內容與位置

| 範圍／管理者 | 來源 | 宣告值 |
| --- | --- | --- |
| 共用基線／nix-darwin | `config/desktop/shared.nix` | 停用 Dock 的最近使用 App 區段；圖示大小為 plist real `43.0`；Finder 直欄顯示方式 `clmv` |
| 筆電觸控板覆寫值／nix-darwin | `hosts/shangkuei-air.nix` | 內建 domain：Clicking 為 integer 0、Dragging 為 integer 0、右鍵為 true、三指拖移為 false、三指點按為 integer 0、第一段與第二段點按閾值為 integer 1 |
| 筆電藍牙觸控板偏好／nix-darwin | `hosts/shangkuei-air.nix` | 前五個值與上列觀察值相同；閾值原本未設定，因此排除 |
| 沿用的偏好／macOS | 沒有新的宣告 | 觀察到的全部六個鍵盤／全域鍵、其他未設定的 Dock／Finder 鍵，以及兩個藍牙閾值 |

Mac Studio 的設定檔（profile）`shangkuei-studio` 也使用這些共用值。它的使用者名稱、家目錄與架構於 2026-12-22 在該機實際查得，並從當天起在該機使用；尚未在全新的機器上完整重現。筆電專屬的觸控板設定不會流入 Studio 的設定檔。`flake.nix` 只計算一次共用值與主機值的遞迴合併，並以 `desktopDefaults.<profile>` 提供；系統模組與可執行的檢查使用同一個結果。

固定版本的原生選項 `dock.tilesize` 接受 integer，但觀察到的值是 plist real。原生觸控板選項還會同時寫入兩個觸控板 domain，並會把 Clicking／Dragging 的 integer 強制轉成 boolean，或寫入原本不存在的藍牙閾值。因此改用受支援的 `CustomUserPreferences` 選項，保留這些確切的型別與 domain。寫入路徑與型別相符時才使用原生選項。不會依文件記載的作業系統預設值推斷不存在的值。

最初未設定的 17 個鍵仍明確排除在這項設定的管理範圍外。之後的限定讀取可能回報它們無法取得；這不代表重新觀察到「未設定」或實際生效的值。它們的實際行為沿用作業系統，沒有跨 macOS 版本固定。這份快照是選定的可重現基線，不是所有桌面偏好，也不保證跨版本有效。日後若要選用更多項目，可加入具體的值，並附上該值自己的權責檢查。

## 唯讀檢查與啟用邊界

```sh
python3 scripts/check-desktop.py --profile shangkuei-air
python3 scripts/check-desktop.py --profile shangkuei-air --compare-snapshot .runs/20261123T041901Z-desktop-observation/receipt.json
```

這個輔助腳本只讀取允許清單；預設模式驗證目前儲存的值與 plist 型別，並把其餘的鍵記錄為未納管。`--observe` 明確回報目前值與期望值的差異，供啟用前審閱，不要求兩者相等；格式錯誤的值或選定項目讀取失敗，仍會使檢查失敗。`--compare-snapshot` 還會拒絕任何未在已核准的觀察紀錄中以相同型別與值儲存的宣告。不受支援或重複的宣告會使檢查失敗，而不會悄悄略過檢查。`--snapshot-only` 擷取同一組限定的觀察值，不執行 Nix evaluation。

啟用審閱前，先建置筆電的系統。`review-nix-activation.py` 會記錄合併共用與主機後的有效宣告、目前選定偏好的值與型別，以及與期望值的明確差異，並檢查產生的 plist 指令是否完全相符，以及該指令片段是否包含在已建置且不可變的啟用腳本中。審閱紀錄（receipt）除了綁定來源與 store 路徑及既有檔案的中繼資料，也綁定這些選定的可變偏好；若有偏移，驗證會在 sudo 之前拒絕繼續。審閱紀錄也會以 `orcaVersion` 記錄已安裝的 Orca 版本（無法讀取時為 `null`）；Orca 會自行更新，因此審閱與啟用之間的更新不算偏移。已安裝的 Orca 若低於腳本中的 `ORCA_MINIMUM`，審閱與啟用都會停止；啟用不會升級 Orca，請自行更新。無法讀取版本時，會顯示一行提醒並繼續。

經審閱的桌面 closure 恰好產生 15 次偏好寫入，沒有寫入鍵盤偏好、沒有刪除任何偏好，也沒有寫入原本不存在的藍牙閾值。它固定版本的模組重新啟動了這個使用者的 Dock，因為宣告了一個原生 Dock 選項，即使選定的值已與當時的偏好相符。沒有宣告重新啟動 Finder。其他一般的系統／Home Manager 影響仍由完整的啟用盤點涵蓋。日後的系統變更需要新的確切審閱紀錄；已完成的啟用所用的審閱紀錄屬於歷史紀錄。

擁有者啟用了確切且乾淨的桌面 revision `2bb7097d0c29ef83c715a178d67025f0838cedc2`，closure 為 `/nix/store/lc0dngm77lm6rfm1ryym913p5l7gfdg0-darwin-system-26.05.d31953c`。完整的啟用後紀錄 `.runs/20261123T055237Z-desktop-post-activation/receipt.json` 通過全部十五個選定值與型別的檢查，以及限定範圍的系統／設定／安裝器檢查。擁有者確認 Dock／Finder／觸控板運作正常，並保留既有習慣。舊的啟用前審閱紀錄現在屬於歷史紀錄，不得重新執行。

## Commit 簽署

Commit 預設不簽署（`~/.config/git/identity` 中的 `commit.gpgSign false`）。簽署金鑰、SSH 格式與 `allowed_signers` 仍已設定，因此需要簽署的 repository 可用 `git config commit.gpgsign true` 自行啟用，之後它的 commit 就需要 YubiKey。
