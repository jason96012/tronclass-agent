# Phase 5.2 安全稽核覆蓋率（SECURITY COVERAGE）

**基準**：commit `5536217`　**環境**：本機隔離（原始碼靜態審查 ＋ fixture `http://127.0.0.1:8790`）
**禁止項（已遵守）**：未連正式站、未用真實帳號、未呼叫第三方服務、未 `cargo`／`rustc`／Docker build、未部署、未 push／merge。

---

## 0. 三種證據分開統計（本階段最重要的紀律）

| 證據類型 | 可驗證 | 本階段數量 | 產出位置 |
|---|---|---|---|
| **STATIC**（讀原始碼即可確定） | ✅ 可立即重跑 | 269 條路由 × 授權分類、12 條規則 × OWASP、20 項人工對照 | `reports/phase5.2/stats/routes.json`、`stats/rules.json` |
| **FIXTURE**（本機瀏覽器真實操作） | ✅ 可立即重跑 | 13 PASS（7＋S2–S7） | `reports/phase5.2/tests/fixture-security.log`、`stats/fixture-security.json` |
| **BACKEND**（需真實 Rust 後端／SQLite／認證） | ❌ **BLOCKED**（禁編譯／禁部署） | 10 項 fixture 測項 ＋ 4 項修復驗證 ＋ 27 條 Phase 5.1 遺留 | `BACKEND_PENDING_TESTS.md` |

**規則**：BACKEND 類一律不得標 PASS。本階段沒有任何一項後端行為被宣稱「已驗證」。

---

## 1. OWASP Top 10 (2021) 對照

| # | 類別 | 本階段檢查了什麼 | 證據 | 結果 |
|---|---|---|---|---|
| A01 | Broken Access Control | 269 條路由逐條解析 handler 授權（admin 118／session 39／share_token 14／proxy_token 7／public 80／待人工 11）；IDOR（作業附件／課表／檔案／分享）；角色邊界（訪客／使用者／viewer／admin／代理 grant）；前端 55 條路由的 permission 宣告 | STATIC：`phase52_static_audit.py`、`PERMISSION_MATRIX.md` §4–§7；FIXTURE：`S7` | **1 個真缺陷已修（F-52-01）**；1 個文件與實作不一致（F-52-03，OPEN）；IDOR 面無問題 |
| A02 | Cryptographic Failures | token 熵（256-bit CSPRNG）、落盤雜湊（SHA-256）、Cookie 屬性、at-rest 加密（master key＋版號輪替）、HMAC 簽章（分享／Office／CSRF）、密碼雜湊（Argon2） | STATIC：`mod.rs::create_session_with_rotation`、`secret_encryption.rs`、`csrf.rs`、`files.rs` 簽章函式；FIXTURE：`S1`、`S2` | **1 個真缺陷已修（F-52-02，token 落地繞過 HttpOnly）**；其餘合格 |
| A03 | Injection | SQL 拼接（R4）、HTML sink（R5、`innerHTML`／`insertAdjacentHTML`）、`eval`／`new Function`（R6）、inline handler（R7）、client-log 欄位淨化 | STATIC：`rules.json` R4=3（全部已驗證安全）、R5=4（常數模板）、R6=0、R7=3（CSP 已擋）；FIXTURE：`S4` | 無注入缺陷（F-52-05 為功能觀察） |
| A04 | Insecure Design | 速率限制覆蓋（R9，13 條認證／憑證端點）、body 上限、分享密碼嘗試上限、請求大小限制 | STATIC：`rules.json` R9、各 handler；`pub_rate_exceeded_scoped` 三層限制 | 合格（R9 初版曾誤判 `/pub/share/unlock`，已人工更正） |
| A05 | Security Misconfiguration | CSP（含 `script-src-attr`、Trusted Types）、HSTS、XFO、COOP／COEP／CORP、Referrer-Policy、Permissions-Policy、CORS、伺服器標頭、`noindex` | STATIC：`mod.rs::admin_security_headers_middleware`／`format_csp`；`rules.json` R8 | 強；`unsafe-inline` 僅存在於 `style-src-attr` 的 Report 模式（可切 enforce） |
| A06 | Vulnerable & Outdated Components | 第三方前端套件版本與載入來源、是否同源、是否有 integrity 需求 | STATIC：`asset_versions.rs` 白名單；FIXTURE：`S5` | 只載入同源；**版本 CVE 掃描需連網 → 本階段不做**（見 §4） |
| A07 | Identification & Authentication Failures | 登入（IP＋帳號雙鑰匙、失敗計數、自動黑名單）、session 輪替與重放偵測、`must_change_password`、Passkey／OIDC 邊界、登出、Token 不落 URL | STATIC：`auth.rs::admin_login_handler`、`session_cookie_to_query_middleware`、`csrf.rs`；FIXTURE：`S1`、`S3` | 前端面合格；登入/Passkey/OIDC 的**執行期**行為 → BACKEND |
| A08 | Software & Data Integrity | 靜態資產白名單（`include_str!` 精確比對）、頁面資源無路徑拼接、`workspace.rs` 對 `routes.json` 的一致性測試 | STATIC：`workspace.rs` 的 `PAGE_SCRIPTS` 完全比對 | 合格（本階段新增的 `navigation-boot.js` 也走同一份白名單） |
| A09 | Logging & Monitoring Failures | 敏感值是否進日誌（R3=0）、審計事件（`activity_events`／`login_events` 10 處寫入點）、client-log 淨化與速率限制、日誌注入 | STATIC：`rules.json` R3；`record_persistent_login_event`、`record_audit` | 遮蔽合格；**審計涵蓋不完整**（僅登入／黑名單／部分管理操作），列觀察 |
| A10 | SSRF | 反向代理上游 base（config，非使用者輸入）、路徑拼接後 host 不變、Office 預覽固定網域、翻譯固定 Google 端點、WebDAV／iClass 走 config provider | STATIC：`rules.json` R2（60 處 client 建立點逐一檢視）、`tc_proxy.rs` | 無可利用 SSRF |

其他專項（任務要求逐項覆蓋）：

| 專項 | 檢查方式 | 結果 |
|---|---|---|
| 存取控制／權限矩陣 | STATIC 269 條 → `PERMISSION_MATRIX.md` | 完成 |
| IDOR | STATIC（`resolve_targets`、`resolve_homework_target`、`session_materials_root`） | 無缺陷 |
| CSRF | STATIC（middleware＋HMAC）＋FIXTURE（S3 前端確實附標頭） | 無缺陷（伺服器端拒絕 → BACKEND） |
| XSS | STATIC（R5–R7）＋FIXTURE（S4 DOM 無 inline handler） | 無高危 |
| SQL Injection | STATIC（R4＋`check_sql_identifier`） | 無 |
| SSRF | STATIC（R2＋代理設計） | 無 |
| 路徑穿越 | STATIC（`safe_relative_path`／`openat`）+ 端點清單 | 無（執行期 → BACKEND） |
| 敏感資訊洩漏 | STATIC（R10、日誌）＋FIXTURE（S7）＋ 路由分類 | F-52-01 已修 |
| CSP／CORS／安全標頭 | STATIC（完整字串） | 強（實際回應標頭 → BACKEND） |
| Rate limiting | STATIC（R9 13 條） | 合格（執行期 → BACKEND） |
| IP 黑名單 | STATIC | 合格，但 DB 失敗 fail-open（F-52-04，已記錄） |
| 憑證加密／Master Key | STATIC（信封＋輪替＋fail-closed） | 合格 |
| 審計紀錄 | STATIC（10 個寫入點） | 部分（列觀察） |
| 日誌遮蔽 | STATIC（R3=0、`redact_exact_secret`） | 合格 |
| V6 Router／Shell／前端快取／跨頁生命週期是否削弱安全 | STATIC 逐檔比對 `navigation.js`／`subpage-fetch.js`／`session-security.js`／`live-events.js`；FIXTURE S1–S6 | 未削弱（Shell 只用 `ctx.signal` 管生命週期；快取一律 `credentials:'same-origin'`＋`cache:'no-store'`；`tronAdminToken` 在 shell 內固定回空字串） |
| Git diff 安全退化（Phase 1–5.1） | `git diff bef4845..5536217 -- src` 逐條看刪除行 | **沒有**安全檢查被刪；只有重構搬移（`data-csrf` 注入仍在 `pages.rs::auth_attrs`、DOMPurify 仍有 7 處使用） |

---

## 2. 規則掃描結果（可重跑）

```
$ python3 tools/phase52_static_audit.py     # 路由 → handler → 授權分類
$ python3 tools/phase52_rules.py            # 12 條 OWASP 規則
$ python3 tools/phase52_matrix.py           # → PERMISSION_MATRIX.md
$ python3 tools/phase52_fixture_security.py # → FIXTURE 測項（需先 bash tools/_srv_restart.sh）
```

| 規則 | 命中 | 處置 |
|---|---|---|
| R1 未受保護的管理路由 | **12 → 11**（修復後） | 修復前 12 條全部人工判定：11 條為設計上的公開端點，1 條為真缺陷（F-52-01）；修好後 admin 分類由 117 增為 118 |
| R2 對外 HTTP client | 60 | 逐一檢視：上游全部來自 config／固定端點，無使用者可控 host |
| R3 敏感值進日誌 | **0** | — |
| R4 SQL 字串拼接 | 3 | 全部經 `check_sql_identifier`（`[A-Za-z0-9_]`） |
| R5 HTML sink | 4 | 全部為常數模板（空狀態／固定 SVG），無使用者資料插值 |
| R6 `eval`／`new Function` | **0** | — |
| R7 inline handler | 3 | 被 CSP `script-src-attr 'none'` 封鎖（F-52-05 觀察） |
| R8 CSP `unsafe-*` | 8 | 全部是 `style-src-attr` 的 Report 模式或註解說明，**script 端無 unsafe** |
| R9 認證端點速率限制 | 13 | 13 條中 12 條有速率限制；`/pub/share/unlock` 使用另一套 `pub_rate_exceeded_scoped`（人工更正為「有」） |
| R10 硬編碼密鑰 | 1 | `#[cfg(test)]` 內的測試值 |
| R11 token 走 query string | 58 | 逐檔檢視：`withToken()` 已全部中性化（`TOKEN_STORAGE_PURGE_V1`）；剩餘是 `?token=` 的**清理**邏輯與註解（F-52-02 已一併收乾淨） |
| R12 `is_admin` 可疑簡化 | 17 | 全部是正常的 `is_admin = role == "admin"` 等賦值，無註解掉的檢查 |

---

## 3. FIXTURE 測項（13 PASS、10 BLOCKED）

| 測項 | 結果 | 說明 |
|---|---|---|
| S1 ×7 頁：`?token=` 不落地、`tronAdminToken()` 空字串 | PASS | 修復後 |
| S2 session-security.js 的 Storage 攔截有效 | PASS | 防護本體 |
| S3 非 GET `/admin/api/*` 會附 `X-CSRF-Token`（GET 不附） | PASS | 以伺服器端收到的 header 為準 |
| S4 頁面 DOM 無 inline 事件屬性 | PASS | 6 個代表頁 |
| S5 只載入同源／白名單 script | PASS | 4 個代表頁 |
| S6 `target=_blank` 皆帶 `rel=noopener` | PASS | 4 個代表頁 |
| S7 API 回應不含 password／token／secret | PASS | 4 個端點取樣 |
| S8–S17（waf/stats 401、viewer 寫入、檔案端點 401、路徑穿越、分享簽章、CSRF 403、安全標頭、登入速率、OIDC／Passkey、審計寫入） | **BLOCKED** | 需真實後端；已全部轉入 `BACKEND_PENDING_TESTS.md` |

---

## 4. 本階段**沒有**覆蓋到的範圍（誠實列出）

| 範圍 | 為何沒做 |
|---|---|
| 第三方套件已知漏洞（CVE）掃描 | 需要連網抓 advisory 或相依樹鎖檔；本階段禁止外部連線與安裝套件 |
| Rust 端的編譯期檢查（`cargo clippy`／`cargo audit`） | 使用者明令禁止 `cargo`／`rustc` |
| 執行期的認證／授權／標頭／速率限制行為 | 需真實後端與 SQLite；fixture 沒有這些語意 |
| 真實瀏覽器的 CSP 違規報告蒐集（`/csp-report`） | 需正式部署的 `report-uri` 端點 |
| 滲透測試（主動攻擊、fuzzing） | 只能對 fixture；對 fixture 做攻擊沒有意義（fixture 不是正式程式碼路徑） |
| 多副本／多實例的 session 一致性 | 需真實部署 |
| TLS 設定（密碼套件、憑證鏈） | 由反向代理／Cloudflare 提供，不在本 repo |

上述全部屬於「後續真實後端驗收」清單的一部份或明確 out-of-scope，**不計入任何 PASS**。
