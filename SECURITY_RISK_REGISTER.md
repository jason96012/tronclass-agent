# 安全風險登記冊（SECURITY_RISK_REGISTER.md）

**日期**：2026-12-28　**基準 commit**：`f217502`
**原則**：`MITIGATED` 與 `BLOCKED` 項目**絕不**標記為 `FIXED`；所有風險維持完整揭露與追蹤。

| 風險 ID | 套件與版本 | 關聯公告 | 狀態 | 緩解措施與殘餘風險 |
|---|---|---|---|---|
| SRR-01 | `rustls@0.22.4` / `rustls-webpki@0.102.8` | 7 項（`RUSTSEC-2026-0349/0346/0104/0098/0382/0049/0099`） | **BLOCKED** | 由 `serenity@0.12.5` 引入（Discord Gateway）；主 HTTP client `reqwest@0.12.28` 已使用修補版 `rustls@0.23.49` / `rustls-webpki@0.103.17`。待上游 `serenity` 釋出相容版本後升級。 |
| SRR-02 | `libsqlite3-sys@0.30.1` | `RUSTSEC-2026-0459` | **BLOCKED** | 由 `sqlx-sqlite@0.8.6` 固定；所有 SQL 均參數化且僅限本機隔離資料庫。待 `sqlx >= 0.9` 釋出後升級。 |
| SRR-03 | `rmcp@0.12.0` | `RUSTSEC-2026-0462`, `RUSTSEC-2026-0189` | **MITIGATED** | 僅由 optional `ocr` feature（`ddddocr@1.0.0`）引入；CI 已加入防護確認 `--no-default-features` 不會編譯此套件。 |
| SRR-04 | `lru@0.16.4` | `RUSTSEC-2026-0253`（unsound） | **MITIGATED** | 同 SRR-03，正式建置 `--no-default-features` 下不會編譯。 |
| SRR-05 | `rsa@0.9.10` | `RUSTSEC-2023-0071` | **BLOCKED** | 由 `jsonwebtoken@10.4.0` 間接引入；無 semver 相容補丁，待上游升級。 |
| SRR-06 | `crypto-bigint@0.5.5` | `RUSTSEC-2026-0387` | **BLOCKED** | 由 `elliptic-curve@0.13.8`（`p256@0.13` Web Push）間接引入；待上游升級。 |
| SRR-07 | `curve25519-dalek@4.1.3` | `RUSTSEC-2026-0620` | **BLOCKED** | 由 `ed25519-dalek@2.2.0` 間接引入；待上游升級。 |
| SRR-08 | `chrono`/`paste`/`rustls-pemfile`/`ttf-parser` | 4 項 unmaintained | **ACCEPTED** | 目前均無固定修復版本。 |
