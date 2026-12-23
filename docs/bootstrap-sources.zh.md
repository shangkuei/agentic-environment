<!-- source-sha256: 50b4658f909ebff2e6ab1d32507c1f4872e3f11542ea69aa630f60a2ca067aea -->

# 初始安裝來源與驗證

[English](bootstrap-sources.md)

查核日期為 2026-11-18。確切的來源 revision 與執行檔 checksum 記錄在 `tools/versions.json` 與 `flake.nix`。

- [nix-darwin 的前置條件與 flake 設定](https://github.com/nix-darwin/nix-darwin)：需要多使用者的 Nix 實作，並支援以 flake 定義系統。初始的發布系列為 26.05，固定在解析後的 commit。
- [Home Manager 的 nix-darwin flake 整合](https://nix-community.github.io/home-manager/nix-flakes/nix-darwin.html)：Home Manager 整合在同一個系統圖（system graph）中，跟隨同一個 Nixpkgs 輸入，並啟用全域套件與使用者套件。
- [NixOS 安裝器](https://github.com/NixOS/nix-installer/tree/2.35.4)：固定版本的 Apple Silicon 原生執行檔，已核對 GitHub 發布的 asset digest；以管理員權限安裝時會寫入系統狀態，並保留解除安裝用的紀錄。在這台主機上，plan 與 install 都需要 root。`sudo -n true` 回報需要密碼。
- [Homebrew 7.0.21 安裝套件](https://github.com/Homebrew/brew/releases/tag/7.0.21)：`Homebrew.pkg` 採用 GitHub 發布的 asset digest，在執行 `installer` 前核對；套件經 Apple 簽署與公證。查核日期為 2026-12-21。
- NixOS/nix-installer 2.35.4 的 Linux asset（`x86_64-linux`、`aarch64-linux`）：採用 GitHub 發布的 asset digest，於 2026-12-21 固定，供 `scripts/bootstrap-linux.sh` 使用。

初始安裝沒有安裝任何 Codex 整合 hook、憑證或 shell 設定。檔案驗證與執行檔檢查屬於輔助證據；GUI／agent 執行、Nix 啟用及第二台主機的重現，各自保留自己的結果。
