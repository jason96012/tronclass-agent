# Phase 5.3.1 相依套件稽核報告（DEPENDENCY_AUDIT.md）

**日期**：2026-12-28　**來源**：GitHub Actions Run `52256382571`（`cargo-audit` 最新版 + RustSec advisory-db）

## 1. 總覽

- **Vulnerabilities**：**13 項**（exit code `1`）
- **Allowed warnings**：**5 項**（4 項 unmaintained + 1 項 unsound）
- **MSRV**：**1.89.0**（`uuid@1.30.0`）

## 2. 已確認之關鍵漏洞與警告（摘要自 PR #1 日誌）

| Crate | 版本 | 類型 | ID | 修復建議 |
|---|---|---|---|---|
| `rustls-webpki` | `0.102.8` | vulnerability | `RUSTSEC-2026-0098` | 升級至 `>=0.103.12` |
| `rustls-webpki` | `0.102.8` | vulnerability | `RUSTSEC-2026-0382` | 升級至 `>=0.103.16` |
| `rustls-webpki` | `0.102.8` | vulnerability | `RUSTSEC-2026-0049` | 升級至 `>=0.103.10` |
| `rustls-webpki` | `0.102.8` | vulnerability | `RUSTSEC-2026-0099` | 升級至 `>=0.103.12` |
| `lru` | `0.16.4` | warning (unsound) | `RUSTSEC-2026-0253` | 升級至 `>=0.18.2` |
| `chrono` | `0.4.46` | warning (unmaintained) | `RUSTSEC-2026-0543` | 無固定升級版本 |
| `paste` | `1.0.15` | warning (unmaintained) | `RUSTSEC-2024-0436` | 無固定升級版本 |
| `rustls-pemfile` | `2.2.0` | warning (unmaintained) | `RUSTSEC-2025-0134` | 無固定升級版本 |
| `ttf-parser` | `0.25.1` | warning (unmaintained) | `RUSTSEC-2026-0192` | 無固定升級版本 |

> 完整 13 項清單請下載 GitHub Actions Artifact `phase53-runtime-artifacts`（Run `52256382571`）中的 `cargo-audit.json` / `cargo-audit.log`。
