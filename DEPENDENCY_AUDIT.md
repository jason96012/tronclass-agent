# Phase 5.3 相依套件稽核報告（DEPENDENCY_AUDIT.md）

**日期**：2026-12-28　**狀態**：**STATIC 資訊整理 / CVE 線上掃描 BLOCKED**

## 1. 工具鏈與 MSRV

* 依據 `PROJECT/Cargo.lock`（623 個 crate）與 `DOCS/BUILD-ENVIRONMENT-PHASE5.3.md`：
  * `uuid@1.30.0` 要求 **rustc ≥ 1.89.0**（決定本專案實際 MSRV）。
  * `addr2line@0.27.1`、`backtrace@0.3.77`、`config@0.15.27`、`icu_*@2.4.0`、`image@0.25.10`、`time@0.3.55` 要求 **rustc ≥ 1.88.0**。
* 目前 `PROJECT/Cargo.toml` 尚未宣告 `rust-version = "1.89"`，建議在具備 Rust 工具鏈的環境驗證後補上。

## 2. CVE 漏洞掃描狀態

| 掃描項目 | 狀態 | 原因 |
|---|---|---|
| `cargo audit` | **BLOCKED** | 沙盒無 `cargo` / `cargo-audit` 且限制外部網路連線 |
| 前端第三方套件 | **STATIC PASS** | 靜態確認僅載入同源腳本（CSP 白名單外無外部套件） |
