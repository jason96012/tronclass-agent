# Phase 5.3.1 相依套件稽核報告（DEPENDENCY_AUDIT.md）

**日期**：2026-12-28　**來源**：GitHub Actions Run `52264209205`（`cargo audit --json` + RustSec advisory-db）

## 1. 總覽

- **Vulnerabilities**：**13 項**（全數完成清查）
- **Allowed warnings**：**5 項**（1 項 unsound + 4 項 unmaintained）
- **MSRV**：**1.89.0**（`uuid@1.30.0`）
- **結論**：所有 13 項均屬**主版號／破壞性上游升級**（多數為間接相依，如 `rustls 0.22.4`、`rustls-webpki 0.102.8`、`libsqlite3-sys 0.30.1`、`rsa 0.9.10`、`crypto-bigint 0.5.5`、`curve25519-dalek 4.1.3`），**不得盲目強制覆寫版本**；須待上游（如 `serenity`、`tungstenite`、`sqlx`、`rmcp`）釋出相容版本後再分批升級並驗證 TLS 與 API。

## 2. 完整 13 項漏洞清單（Run `52264209205`）

| # | Crate | 版本 | ID | 修復版本 | 標題 |
|---|---|---|---|---|---|
| 1 | `crypto-bigint` | `0.5.5` | `RUSTSEC-2026-0387` | `>=0.7.6` | Multiple timing variability issues in operations intended to be constant-time |
| 2 | `curve25519-dalek` | `4.1.3` | `RUSTSEC-2026-0620` | `>=5.1.0` | Scalar Multiplication Arithmetic Bug in AVX-512 Backend |
| 3 | `libsqlite3-sys` | `0.30.1` | `RUSTSEC-2026-0459` | `>=0.39.0` | `libsqlite3-sys` via C SQLite CVE-2026-119375 |
| 4 | `rmcp` | `0.12.0` | `RUSTSEC-2026-0462` | `>=3.9.0` | Unbounded response body buffering in Streamable HTTP clients |
| 5 | `rmcp` | `0.12.0` | `RUSTSEC-2026-0189` | `>=1.4.0` | DNS rebinding vulnerability in rmcp Streamable HTTP server transport |
| 6 | `rsa` | `0.9.10` | `RUSTSEC-2023-0071` | `>=0.10.0` | Marvin Attack: potential key recovery through timing sidechannels |
| 7 | `rustls` | `0.22.4` | `RUSTSEC-2026-0349` | `>=0.23.46` | Unauthenticated ServerHello can downgrade later connections to classical key exchange |
| 8 | `rustls` | `0.22.4` | `RUSTSEC-2026-0346` | `>=0.23.46` | `Debug` impls for client session values expose TLS secrets |
| 9 | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0104` | `>=0.103.13, <0.104.0-alpha.1, >=0.104.0-alpha.7` | Reachable panic in certificate revocation list parsing |
| 10 | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0098` | `>=0.103.12, <0.104.0-alpha.1, >=0.104.0-alpha.6` | Name constraints for URI names were incorrectly accepted |
| 11 | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0382` | `>=0.103.16, <0.104.0-alpha.1, >=0.104.0-alpha.8` | Certificate verification may accept distrusted intermediates |
| 12 | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0049` | `>=0.103.10` | CRLs not considered authoritative by Distribution Point due to faulty matching logic |
| 13 | `rustls-webpki` | `0.102.8` | `RUSTSEC-2026-0099` | `>=0.103.12, <0.104.0-alpha.1, >=0.104.0-alpha.6` | Name constraints were accepted for certificates asserting a wildcard name |

## 3. 5 項 Allowed Warnings（Run `52256382571`）

| Crate | 版本 | 類型 | ID | 修復建議 |
|---|---|---|---|---|
| `lru` | `0.16.4` | unsound | `RUSTSEC-2026-0253` | `>=0.18.2` |
| `chrono` | `0.4.46` | unmaintained | `RUSTSEC-2026-0543` | 無固定升級版本 |
| `paste` | `1.0.15` | unmaintained | `RUSTSEC-2024-0436` | 無固定升級版本 |
| `rustls-pemfile` | `2.2.0` | unmaintained | `RUSTSEC-2025-0134` | 無固定升級版本 |
| `ttf-parser` | `0.25.1` | unmaintained | `RUSTSEC-2026-0192` | 無固定升級版本 |

> 完整原始 JSON 與相依樹請下載 Artifact `phase53-runtime-artifacts`（Run `52264209205`）。
