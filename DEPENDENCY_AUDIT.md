# Phase 5.3.1 相依套件稽核與可達性報告（DEPENDENCY_AUDIT.md）

**日期**：2026-12-28　**來源**：`cargo audit --json`（Run `52264209205`）＋ `PROJECT/Cargo.lock` 完整父層追蹤

## 1. 總覽

- **Vulnerabilities**：**13 項**　**Allowed warnings**：**5 項**　**MSRV**：**1.89.0**
- **預設部署建置（`--no-default-features`）**：不包含 `ocr` feature（`ddddocr`），因此 **`rmcp`（2 項漏洞）與 `lru`（1 項 unsound）不會被編譯進入正式二進位檔**。
- **其餘 11 項漏洞**：皆來自上游主版號相依限制（`serenity 0.12.5`、`sqlx 0.8.6`、`p256 0.13`、`ed25519-dalek 2.2.0`、`jsonwebtoken 10.4.0`），目前無 semver 相容的自動升級路徑。

## 2. 分批追蹤與處置評估（Batch 1–5）

| 批次 | 套件 | 版本 | ID | 父層來源（`Cargo.lock`） | 正式建置可達性（`--no-default-features`） | 處置狀態與原因 |
|---|---|---|---|---|---|---|
| **1** | `rustls` | `0.22.4` | `RUSTSEC-2026-0349`, `RUSTSEC-2026-0346` | `tokio-tungstenite@0.21.0`, `tungstenite@0.21.0`, `tokio-rustls@0.25.0`, `ureq@2.12.1`（來自 `serenity@0.12.5`） | **可達**（Discord Gateway） | **BLOCKED（待上游 `serenity` 升級至 `rustls 0.23`）**；主 HTTP client `reqwest@0.12.28` 已使用已修補的 `rustls@0.23.49` |
| **1** | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0104/0098/0382/0049/0099` | `rustls@0.22.4` | **可達**（同上） | **BLOCKED（同上）**；`rustls@0.23.49` 已使用已修補的 `rustls-webpki@0.103.17` |
| **2** | `libsqlite3-sys` | `0.30.1` | `RUSTSEC-2026-0459` | `sqlx-sqlite@0.8.6`（`sqlx@0.8`） | **可達**（SQLite） | **BLOCKED（待 `sqlx >= 0.9` 升級 `libsqlite3-sys >= 0.39.0`）**；所有 SQL 均為參數化查詢且僅限本機隔離資料庫檔 |
| **3** | `rmcp` | `0.12.0` | `RUSTSEC-2026-0462`, `RUSTSEC-2026-0189` | `ddddocr@1.0.0`（optional `ocr`） | **不可達（未編譯）** | **MITIGATED**：預設與正式建置皆以 `--no-default-features` 停用 `ocr` |
| **4** | `rsa` | `0.9.10` | `RUSTSEC-2023-0071` | `jsonwebtoken@10.4.0` | 間接相依 | **BLOCKED（待上游支援 `rsa >= 0.10.0`）**；無強制覆寫以免破壞 API |
| **4** | `crypto-bigint` | `0.5.5` | `RUSTSEC-2026-0387` | `elliptic-curve@0.13.8`（`p256@0.13`） | 可達（Web Push） | **BLOCKED（待 `p256` / `elliptic-curve` 升級 `crypto-bigint >= 0.7.6`）** |
| **4** | `curve25519-dalek` | `4.1.3` | `RUSTSEC-2026-0620` | `ed25519-dalek@2.2.0` | 間接相依 | **BLOCKED（待 `ed25519-dalek` 升級 `>= 5.1.0`）** |
| **5** | `lru` | `0.16.4` | `RUSTSEC-2026-0253`（unsound） | `ddddocr@1.0.0`（optional `ocr`） | **不可達（未編譯）** | **MITIGATED**：同 `rmcp`，`--no-default-features` 下未編譯 |
| **5** | `chrono` / `paste` / `rustls-pemfile` / `ttf-parser` | 既有版本 | unmaintained ×4 | 多數間接相依 | 部分可達 | **ACCEPTED（無固定修復版本）** |

> 未忽略任何 `RUSTSEC` ID、未放寬 TLS 憑證驗證、未修改 `audit` 設定。
