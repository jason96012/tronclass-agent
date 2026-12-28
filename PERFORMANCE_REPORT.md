# Phase 5.3 效能與資源報告（PERFORMANCE_REPORT.md）

**日期**：2026-12-28　**狀態**：**STATIC 檢視完成 / RUNTIME 基準 BLOCKED（無 Rust 工具鏈）**

## 1. 資源配置建議

依據 `DOCS/BUILD-ENVIRONMENT-PHASE5.3.md` 與本機環境實測：

* **編譯並行數**：建議 `CARGO_BUILD_JOBS=1`（低記憶體環境）或 `CARGO_BUILD_JOBS=2`（可用記憶體 ≥ 3.5 GiB）。
* **Debug 資訊**：`CARGO_PROFILE_DEV_DEBUG=0`、`CARGO_PROFILE_TEST_DEBUG=0` 以降低記憶體峰值與磁碟佔用。
* **暫存與建置目錄**：務必放在本機磁碟（`TMPDIR=/var/tmp`、`CARGO_TARGET_DIR=/var/tmp/t53-target`），避免網路檔案系統 I/O 瓶頸。

## 2. 本階段靜態效能與資源檢查（已完成項目）

| 項目 | 結果 | 證據 |
|---|---|---|
| `IP_BLACKLIST_LAST_GOOD` 快取上限 | 已限制 `BLACKLIST_CACHE_MAX_ENTRIES = 2048`、`TTL = 60s` | `PROJECT/src/adapters/admin_web/mod.rs`（避免大量來源 IP 造成記憶體洩漏） |
| API 延遲 / SQLite 鎖定 / CPU 負載 | **BLOCKED** | 需真實編譯後的後端服務與負載測試 |
| 背景任務與執行期記憶體洩漏 | **BLOCKED** | 需真實後端執行期觀測 |
