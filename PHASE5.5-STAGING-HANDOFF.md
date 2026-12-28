# Phase 5.5 Staging 部署交接包（PHASE5.5-STAGING-HANDOFF.md）

**日期**：2026-12-28　**分支**：`arena/a7fc9e45-tronclass-agent`（基準 `f813d90`）
**PR（DO NOT MERGE）**：https://github.com/jason96012/tronclass-agent/pull/1

> **環境限制與誠實聲明**
> 本 Sandbox 無法存取您的 Wings 主機、Docker Daemon、正式資料庫或 Cloudflare Tunnel，因此 **尚未執行任何 Staging 或正式站部署**。本文件提供完整可獨立執行的 Staging 部署、備份、遷移、還原、回滾指令與 11 項相依套件風險決策表；**未修改正式站、正式資料庫、DNS、Cloudflare Tunnel、`main` 分支，亦未合併 PR #1。**

---

## 1. 環境相容性核對

| 元件 | 本版本要求 / 已驗證狀態 | 備註 |
|---|---|---|
| Rust MSRV | `1.89.0`（Run `52254635433`、`52286372341` PASS） | 正式建置必須加 `--no-default-features`（CI Guard `52275040402`） |
| SQLite | `PRAGMA journal_mode=WAL` / `integrity_check=ok` | 64 並行讀（`52286372341`）與 320 並行寫/回滾（`52289869488`）PASS |
| `admin_web` 埠 | 預設 `8080`；**Staging 請改用獨立埠 `18999`** | 避免與正式站與 Cloudflare Tunnel 衝突 |
| Cloudflare Tunnel | **禁止直接指向 Staging** | 僅在人工核准後切換 ingress |
| Wings / Docker | 本 Sandbox 無權限連線 | 請於 Wings 主機以獨立容器／目錄啟動（見 §2） |

## 2. 獨立 Staging 建立與防重複觸發指令（不影響正式站）

```bash
# 在 Wings / Linux 主機執行（與正式站完全隔離）
STAGING_DIR="$HOME/tronclass-staging"
mkdir -p "$STAGING_DIR/config" "$STAGING_DIR/materials"

# 1. 取得 PR #1 驗證分支原始碼（不動 main）
git clone -b arena/a7fc9e45-tronclass-agent https://github.com/jason96012/tronclass-agent.git "$STAGING_DIR/src"
cd "$STAGING_DIR/src/PROJECT"
cargo build --release --no-default-features

# 2. 產生獨立測試金鑰（請勿沿用正式站金鑰）
export TRONCLASS_MASTER_KEY="$(openssl rand -hex 32)"
export TRONCLASS_CSRF_TOKEN_SECRET="$(openssl rand -hex 32)"
export TRONCLASS_ALLOW_INSECURE_LOCAL_HTTP=1

# 3. 複製範例設定並強制隔離端口／關閉外部通知與自動點名
cp config/config.toml.example "$STAGING_DIR/config/config.toml"
# 請手動確認：
#   - webhook_port = 18999
#   - public_base_url = "http://127.0.0.1:18999"
#   - Discord Bot / LINE Push / 自動雷達點名排程於 Staging 設為 enabled = false
#   - 使用全新 accounts.db，不掛載正式站 DB

# 4. 啟動 Staging
"$STAGING_DIR/src/PROJECT/target/release/tronclass_rollcall" "$STAGING_DIR/config/config.toml"

# 5. 基本健康與安全標頭煙測
curl -i http://127.0.0.1:18999/admin/api/blacklist/status
curl -i http://127.0.0.1:18999/admin/api/waf/stats   # 預期 401
```

## 3. 資料庫備份、遷移檢查、還原與回滾

```bash
# 備份（先停服務或使用 sqlite3 .backup 線上安全備份）
BACKUP_DIR="$HOME/tronclass-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
sqlite3 "$STAGING_DIR/config/accounts.db" ".backup '$BACKUP_DIR/accounts.db'"
cp -a "$STAGING_DIR/config/config.toml" "$BACKUP_DIR/"
sqlite3 "$BACKUP_DIR/accounts.db" "PRAGMA integrity_check;"

# 還原 / 回滾
# 1. 停止新版本進程
# 2. cp -a "$BACKUP_DIR/accounts.db" "$STAGING_DIR/config/accounts.db"
# 3. cp -a "$BACKUP_DIR/config.toml" "$STAGING_DIR/config/config.toml"
# 4. sqlite3 "$STAGING_DIR/config/accounts.db" "PRAGMA integrity_check;"
# 5. 啟動舊版 binary 並確認 /admin/api/blacklist/status == 200
```

## 4. 剩餘 11 項未修復相依套件漏洞（供使用者決定是否接受風險）

來源：`DEPENDENCY_AUDIT.md`（Run `52264209205` `cargo audit --json`）。正式建置（`--no-default-features`）已阻斷 `rmcp`（2 項）與 `lru`（1 項 unsound），以下 **11 項** 因上游主版號相依限制維持 **`BLOCKED`（未標記 `FIXED`，未自行接受風險）**：

| # | 套件（版本） | RUSTSEC ID | 父層來源 | 實際影響與可達性 | 緩解措施 |
|---|---|---|---|---|---|
| 1–2 | `rustls` `0.22.4` | `RUSTSEC-2026-0349`, `0346` | `serenity 0.12.5` | **可達**（Discord Gateway）；主 HTTP `reqwest` 已用已修補 `rustls 0.23.49` | 待上游 `serenity` 升級至 `rustls 0.23` |
| 3–7 | `rustls-webpki` `0.102.8` | `RUSTSEC-2026-0104`, `0098`, `0382`, `0049`, `0099` | `rustls 0.22.4` | **可達**（同上 Discord Gateway）；`rustls 0.23` 已用已修補 `0.103.17` | 同上 |
| 8 | `libsqlite3-sys` `0.30.1` | `RUSTSEC-2026-0459` | `sqlx-sqlite 0.8.6` | **可達**（SQLite） | 全數參數化查詢、本機隔離 DB；待 `sqlx >= 0.9` |
| 9 | `rsa` `0.9.10` | `RUSTSEC-2023-0071` | `jsonwebtoken 10.4.0` | 間接相依（Marvin Attack） | 待上游支援 `rsa >= 0.10.0` |
| 10 | `crypto-bigint` `0.5.5` | `RUSTSEC-2026-0387` | `p256 0.13` | 可達（Web Push） | 待上游升級 `crypto-bigint >= 0.7.6` |
| 11 | `curve25519-dalek` `4.1.3` | `RUSTSEC-2026-0620` | `ed25519-dalek 2.2.0` | 間接相依 | 待上游升級 `>= 5.1.0` |

**下一步**：請於 Wings 主機完成上述獨立 Staging 驗收，並回覆確認：(a) 是否接受上述 11 項上游相依風險、(b) 是否核准進入正式部署。
