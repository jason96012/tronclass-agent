# Phase 5.5 Release Candidate — 部署、回滾與風險清單（PHASE5.5-RELEASE-CANDIDATE.md）

**日期**：2026-12-28　**分支**：`arena/a7fc9e45-tronclass-agent`（基準 `f852054`）
**PR（未合併，DO NOT MERGE）**：https://github.com/jason96012/tronclass-agent/pull/1

---

## 1. 已鎖定真實 CI / Runtime 驗證證據

| 項目 | Run ID | 結論 |
|---|---|---|
| 編譯 / 測試 / Clippy / JS / 靜態安全 | `52254635433`、`52275517682` | **PASS** |
| CI Guard（`--no-default-features` 排除 `rmcp`/`lru`/`ddddocr`） | `52275040402` | **PASS** |
| 完整 `admin_web` 啟動＋安全標頭（CSP/HSTS/XFO/nosniff） | `52280550068` | **PASS** |
| `public?` 契約＋`c=1/10/25/50` 壓測 | `52282591555` | **PASS** |
| `/number=200`、`/pub/share` 無效簽章 `403`、`c=20 n=500` | `52285044055` | **PASS** |
| **600s 持續負載（23,200 req, 0 err, ΔRSS=0KB, ΔFD=0）＋SQLite 64 讀** | `52286372341` | **PASS** |
| **SQLite 320 並行寫/回滾/恢復＋F-52-02 5 檔 JS 驗證** | `52289869488` | **PASS** |

## 2. Staging 部署與正式部署操作指令

```bash
# 1. 建置正式版 binary（維持 --no-default-features）
cd PROJECT
cargo build --release --no-default-features

# 2. 備份既有設定與 SQLite 資料庫
BACKUP_DIR="backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
cp -a config/ "$BACKUP_DIR/config/"

# 3. 驗證 SQLite 備份完整性
sqlite3 "$BACKUP_DIR/config/accounts.db" "PRAGMA integrity_check;"

# 4. 部署必要環境變數（請勿寫入 Git）
# export TRONCLASS_MASTER_KEY="<32-byte-hex>"
# export TRONCLASS_CSRF_TOKEN_SECRET="<32-byte-hex>"
```

## 3. 版本回滾指令（Rollback）

```bash
# 1. 停止新版本服務
# 2. 還原舊版 binary 與備份的 config/（含 accounts.db）
cp -a "$BACKUP_DIR/config/" config/
sqlite3 config/accounts.db "PRAGMA integrity_check;"
# 3. 重啟舊版服務並驗證 GET /admin/api/blacklist/status == 200
```

## 4. 剩餘安全風險清單（未自行接受，須使用者確認）

詳見 **`SECURITY_RISK_REGISTER.md`**（SRR-01～SRR-08）與 **`DEPENDENCY_AUDIT.md`**（`cargo-audit` 13 項漏洞＋5 項警告；其中 `rmcp`/`lru`/`ddddocr` 已透過 `--no-default-features` 與 CI Guard `52275040402` 阻斷，其餘上游相依限制項目均維持 `BLOCKED`／`MITIGATED`，**未標記為 `FIXED`**）。
