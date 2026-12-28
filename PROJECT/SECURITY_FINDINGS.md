# Phase 5.2 安全稽核發現（SECURITY FINDINGS）

**基準 commit**：`5536217`（Phase 5.1 封版）　**稽核日期**：2026-12-26
**環境**：只在本機隔離環境（fixture `http://127.0.0.1:8790`＋原始碼靜態審查）。
**未測試**：正式站、真實帳號、任何第三方服務。

**證據分類**（本階段嚴格分開統計，不混算）：

| 代號 | 意思 | 可否執行 |
|---|---|---|
| **STATIC** | 讀原始碼就能確定（含跨檔追蹤、呼叫鏈） | 可立即重跑：`tools/phase52_static_audit.py`、`tools/phase52_rules.py` |
| **FIXTURE** | 在本機 fixture 真的用瀏覽器/HTTP 操作觀測到的行為 | 可立即重跑：`tools/phase52_fixture_security.py` |
| **BACKEND** | 必須真實 Rust 後端／SQLite／認證才驗得到 → 一律 `BLOCKED`，列入 `BACKEND_PENDING_TESTS.md` | 本階段禁止編譯與部署 |

> 嚴重度：🔴 高（可直接造成越權/資料外洩）／🟠 中（需特定條件或屬縱深防禦缺口）／🟡 低（縱深防禦、文件與實作不一致）／⚪ 觀察（非缺陷）

---

## 一、已修復的缺陷

### F-52-01　`GET /admin/api/waf/stats` 完全沒有身分驗證，未登入者即可讀 WAF 遙測　🟠 中　**已修**

**類別**：OWASP A01 Broken Access Control（＋A05 資訊洩漏）

**證據（STATIC，可重跑）**
```
$ python3 tools/phase52_static_audit.py
GET    /admin/api/waf/stats  waf::waf_stats_handler  →  auth = public?（找不到任何授權呼叫）
```
* `src/adapters/admin_web/waf/telemetry.rs::waf_stats_handler` 的簽章原本只有 `State(state)`，
  handler 內沒有任何 `authorize`／`is_admin`。
* 註冊處 `src/adapters/admin_web/mod.rs:3627-3630`：
  ```rust
  .route("/admin/api/waf/stats",
         get(waf::waf_stats_handler).layer(DefaultBodyLimit::max(ADMIN_TINY_BODY_LIMIT)))
  ```
  只加了 body limit，沒有 `.route_layer(...)` 之類的授權層；全域 12 層中介層（見 `PERMISSION_MATRIX.md` §3）
  沒有任何一層做授權。
* 回應內容包含 `rules_version`、`rules_source`、以及各類攻擊命中數（`sql_injections`、`honeypot_probes`、
  `rate_limited`、`anomaly_blocked`…）。

**影響**：任何未登入的訪客（含掃描器）都能取得「哪一版規則在跑、規則從哪來、最近有多少請求被哪一類規則擋下」。
這是攻擊者調整 payload 的免費回饋，也讓防守方失去不透明性。**不含**個資或 session。

**修復**：`src/adapters/admin_web/waf/telemetry.rs`（`WAF_STATS_AUTH_V1`）
```rust
let token = crate::adapters::admin_web::session_token(&headers, &query.token);
let Some(session) = state.authorize(&token).await else { return unauthorized_response(); };
if !session.is_admin { return unauthorized_response(); }
```
與 radar 頁同一套判定（`is_admin`），沿用 `session_token(headers, query.token)` —— 該查詢參數的
`token` 只可能來自 `session_cookie_to_query_middleware` 注入的 HttpOnly cookie 值（外部 `?token=` 一律被剝除）。

**回歸**
* STATIC：重跑 `phase52_static_audit.py` → 該路由分類由 `public?` 變成 `admin`。
* FIXTURE：`S8 未登入 GET /admin/api/waf/stats 應回 401` → **BLOCKED**（fixture 沒有這條路由；
  這是 Rust 層行為，編譯後才能驗）→ 已列入 `BACKEND_PENDING_TESTS.md` **B-52-01**。

---

### F-52-02　5 個頁面仍會把 session token 寫進 localStorage／sessionStorage（HttpOnly 的繞道）　🟠 中　**已修**

**類別**：OWASP A02 Cryptographic Failures／A07（憑證處理）＋A03（XSS 可放大的憑證曝露）

**證據（FIXTURE，修復前實測）**——在 `5536217` 上以 `?token=` 載入頁面後讀 Web Storage：

| 頁面 | localStorage | sessionStorage | `tronAdminToken()` |
|---|---|---|---|
| `/admin/timetable` | `LEAKPROBE123` | – | `LEAKPROBE123` |
| `/admin/logs` | `LEAKPROBE123` | – | `LEAKPROBE123` |
| `/admin/activity` | `LEAKPROBE123` | – | `LEAKPROBE123` |
| `/admin/files` | `LEAKPROBE123` | `LEAKPROBE123` | `LEAKPROBE123` |
| `/admin/health` | –（該頁版本已清空） | – | `''` |

（同一支探針現在已納入 `tools/phase52_fixture_security.py` 的 S1，可重跑。）

**根因**：`js/session-security.js` 是「SECURITY-F03：cookie-only」的實作，它用
`Storage.prototype.setItem` 攔截把 `tronclass_admin_session` 的非 `"cookie"` 值清掉。
但 5 個頁面的**來源端**仍留有舊程式碼：
```js
} else if (token) { localStorage.setItem(LS_SESSION, token); ... }
window.tronAdminToken = function(){ return (localStorage.getItem(LS_SESSION) || '').trim(); };
```
於是安全性完全依賴「另一支腳本先載入並 monkey-patch `Storage.prototype`」——
只要那支腳本沒載入（部署漏檔、CSP 誤擋、快取半套），token 就落進 localStorage，
任何 XSS 都能直接讀走（HttpOnly 的意義被抵銷）。`dashboard.html` 早已把
`window.tronAdminToken` 改成「永遠空字串」，這 5 個檔案沒有跟上，屬**契約不一致**。

**影響**：中等。需要「token 出現在網址」＋「session-security.js 未生效」同時成立；
但一旦成立就是持久化憑證竊取（localStorage 不會隨分頁關閉消失）。

**修復**（`SECURITY_F03_PURGE_V1`，只動這 5 個檔案的舊區塊，不改任何 UI／API）
* `timetable.js`、`logs.js`、`activity.js`、`files.js`：`setItem(LS_SESSION, token)` → `removeItem(LS_SESSION)`
  （`files.js` 的 sessionStorage 同）；`window.tronAdminToken` → 一律 `return '';`
* `health.js`：兩處 `sanitizeCurrentUrl()` 的 token 落地、以及 `doLogin()` 的
  `localStorage.setItem(LS_SESSION, body.token)` 全部改為 `removeItem`。

**回歸**
* FIXTURE：`S1`（7 頁）→ **PASS**，`ls/ss = null`、`tronAdminToken() = ''`。
* FIXTURE：`S2 session-security.js 的 Storage 攔截仍有效` → **PASS**（防護本體沒被動到）。
* 功能回歸：`phase51_flows.py --group C,D` → **25/25 PASS**；`--group H`（timetable／logs／activity／files／health／homework）
  → **8/8 PASS**（含 H4 全站 21 頁零 console error）。
* `node --check` 5 個檔案全數通過（JS 語法檢查，非 Rust 編譯）。

---

## 二、已記錄但**未修**（需產品決策或需真實後端驗證）

### F-52-03　「檢視者（viewer）唯讀」的檔案註解與實作不一致，且被引用的中介層不存在　🟡 低　**OPEN**

**類別**：A01 Broken Access Control（權限邊界）

**證據（STATIC）**
* `src/adapters/admin_web/mod.rs:2280` 寫著：
  「檢視者…**所有 POST /admin/api/* 寫入一律 403**（`require_viewer_readonly_middleware`）」。
* 全 repo 找不到 `require_viewer_readonly_middleware` 的定義（只有這一行註解提到）。
* 實際的 `is_viewer` 檢查只散在個別 handler：`resolve_homework_target()`、`bulletins` 選帳號、
  `account.rs` 的登入守門；**沒有任何全域寫入封鎖**。
* 實際仍可由檢視者發出的寫入端點（從 269 條路由中挑 session 級）：`POST /admin/api/devices/revoke`、
  `bulletins/read`、`bulletins/test`、`ai/summarize`、`files/preview-log`、`push/*`、
  `digest/preference`、`passkey/register/*`、`logout`。全部都是**本人範圍**操作。

**影響**：低。**沒有**發現檢視者可跨帳號讀寫或提權（admin 端點都用 `is_admin` 擋住，
`resolve_targets()` 對非管理員只允許 `session.account_id`）。真正的問題是
「文件宣告的邊界比實作嚴」，下一個維護者可能信任那段註解而放寬其他檢查。

**建議修法（未套用）**：把註解改成實際行為（本人範圍自服務寫入允許），或在
`admin_same_origin_middleware` 之後補一支 `require_viewer_readonly_middleware`
（豁免 `logout`／`session/refresh`／`password`／`passkey/register`／`client-log`）。
**為何本階段不改**：這是**授權行為變更**，本階段禁止 `cargo`／`rustc`，
改完無法編譯、無法跑任何回歸，屬於「用未驗證的程式碼改動授權」——風險高於效益。
已列入 `BACKEND_PENDING_TESTS.md` **B-52-03**（含驗收條件）。

### F-52-04　IP 黑名單在 DB 查詢失敗時 fail-open　🟡 低　**ACCEPTED（既有設計，已記錄）**

**證據（STATIC）**：`src/adapters/admin_web/mod.rs::ip_is_blacklisted()`
```rust
Err(error) => { warn!(...); false }   // 讀取 IP 黑名單失敗，暫不拒絕請求
```
**影響**：SQLite 異常時黑名單失效（可用性優先）。**建議**：對 `/admin/api/*` 改用 fail-closed
（DB 故障本來就會讓 session 驗證失敗，等同拒絕），公開頁維持 fail-open 以免整站不可用。
**本階段不改**：同上（授權路徑變更＋無法編譯驗證）。已列入 `BACKEND_PENDING_TESTS.md` **B-52-04**。

### F-52-05　`dashboard.html` 有 3 處動態 HTML 內嵌 `onclick=`（被 CSP 擋掉）　⚪ 觀察

**證據（STATIC）**：`dashboard.html:2389/2401/2402` 以字串組出
`<span … onclick="window.openUnattendedModal&&…">`。
**判定**：**不是** XSS 風險——CSP 有 `script-src-attr 'none'`，這些 inline handler 瀏覽器一律不執行；
FIXTURE 的 `S4 頁面 DOM 無 inline 事件屬性` 也是 PASS（實際渲染後沒有任何 inline handler 存在於 DOM）。
真正影響是**功能**：那幾個「未點名徽章」的點擊不會作用（Phase 5.1 H1 掃描把它們算成有反應，
因為 `data-view-unattended` 另外有委派處理）。建議 Phase 5.3 改 `addEventListener`。
**不在本階段修**：屬 UI 行為變更（Phase 4.6.1 已鎖定 UI）。

---

## 三、稽核過並判定「無問題」的項目（附證據，避免下一個人重做）

| 項目 | 結論 | 證據 |
|---|---|---|
| SQL Injection | 無 | 全庫只有 3 處 `format!` 進 SQL，全部是 `pragma_table_info`／`ALTER TABLE` 的表名／欄名，且都先過 `check_sql_identifier()`（只允許 `[A-Za-z0-9_]`）；其餘查詢一律 `?` 參數化（`src/db/*`） |
| 路徑穿越 | 無 | `safe_relative_path()` 拒絕絕對路徑／磁碟機代號／`..`／NUL／控制字元；`secure_existing_material_path()` 再 canonicalize＋前綴檢查＋拒 symlink；Linux 走 `openat(O_NOFOLLOW)` |
| IDOR（作業附件／課表／檔案） | 無 | 非管理員帶他人 `account_id` → `unauthorized_response()`（`resolve_homework_target`、`resolve_targets`）；檔案根目錄由 `session_materials_root(session)` 推導 |
| 分享連結／Office 預覽 | 無 | HMAC-SHA256 綁 `path+exp+sid`＋purpose 字串分離；`verify_slice`（固定時間）；撤銷清單；解鎖 cookie `Path=/pub`、`HttpOnly`、`Secure`、`SameSite=Lax` |
| 分享密碼暴力破解 | 已防護 | 三層速率限制＋Argon2＋每次嘗試寫 `share_access_append` |
| CSRF | 已防護 | `admin_same_origin_middleware`：同源（Origin／Sec-Fetch-Site）＋`X-CSRF-Token`（HMAC(account_id)、`verify_slice`）；豁免僅 logout／geo request-access。FIXTURE S3 驗證前端確實會附標頭 |
| Session token 外洩到 URL／日誌 | 已防護 | `session_cookie_to_query_middleware` 對所有 `/admin` 路徑**先剝除**外部 `?token=` 再注入 cookie 值；`/` 的 redirect 另外剝一次 |
| Cookie 屬性 | 合格 | `HttpOnly`、`SameSite=Lax`、HTTPS 下 `Secure`；refresh token 只在 HttpOnly cookie；session 落盤為 `SHA-256(token)`（`SESSION_TOKEN_HASH_V1`） |
| CSP | 強 | `script-src 'self' + sha256`、`script-src-attr 'none'`、`object-src 'none'`、`frame-ancestors 'none'`、`require-trusted-types-for 'script'`、`trusted-types default dompurify`；無 `unsafe-eval`；`unsafe-inline` 只出現在 **style-src-attr** 的 Report 模式（可用 `csp_style_attr_mode=enforce` 收緊） |
| CORS | 同源 | 全站沒有任何 `Access-Control-Allow-Origin` 產生器（`/pub/*` 只放寬 CORP／XFO 讓分享頁可被嵌入） |
| 安全標頭 | 齊備 | `nosniff`、`X-Frame-Options: DENY`（預覽 `SAMEORIGIN`）、`Referrer-Policy: no-referrer`（首頁 `strict-origin-when-cross-origin`）、`COOP: same-origin`、`COEP: credentialless`、`CORP`、HSTS、`Permissions-Policy` |
| 速率限制／登入防暴力 | 合格 | 登入同時做 IP 與帳號兩把鑰匙（IPv6 用群組鍵）、失敗寫 `login_events`、超過門檻自動黑名單；client-log、push test、passkey、分享解鎖皆有獨立限制 |
| 加密（at rest） | 合格 | `TRONCLASS_MASTER_KEY`（32 bytes hex）＋版號信封＋`MASTER_KEY_OLD` 輪替；缺 key 時**拒絕儲存**並阻止登入送出（fail-closed） |
| 靜態注入（XSS sink） | 無高危 | 全站無 `eval`／`new Function`；4 處 `innerHTML` 插值全部是常數模板（`panels.js` 空狀態、`files.js`／`timetable.js` 固定 SVG）；伺服器端文字一律經 `esc()` 或 DOMPurify（7 處） |
| 前端供應鏈 | 同源 | FIXTURE S5：4 個代表頁只載入同源 script（`static.cloudflareinsights.com` 為既有白名單，CSP 明列） |
| 反向連結劫持 | 無 | FIXTURE S6：`target=_blank` 全部帶 `rel=noopener` |
| API 回應敏感欄位 | 無 | FIXTURE S7：`files/list`、`shares`、`homework`、`status` 回應不含 `password`／`token`／`secret` |
| 硬編碼密鑰 | 無 | 全庫唯一命中是 `src/adapters/line/client.rs:721` 的**測試 fixture** `"isolated-test-secret"`（在 `#[cfg(test)]` 內） |
| 日誌遮蔽 | 合格 | `tracing::` 沒有任何一行直接輸出 password／secret／token（R3 = 0）；rollcall 有 `redact_exact_secret`；Discord／LINE 適配器以 `<redacted>` 欄位輸出 |

---

## 四、統計

| 類別 | 數量 | 已修 | 待後端驗證 |
|---|---|---|---|
| 🔴 高 | 0 | – | – |
| 🟠 中 | 2（F-52-01、F-52-02） | **2** | F-52-01 需編譯驗證 |
| 🟡 低 | 2（F-52-03、F-52-04） | 0（決策／風險接受） | 2（B-52-03、B-52-04） |
| ⚪ 觀察 | 1（F-52-05） | 0（UI 鎖定） | – |
| 稽核過無問題 | 20 項 | – | – |

**一句話結論**：這個 codebase 的認證／CSRF／CSP／路徑處理／簽章／加密做得比一般專案紮實；
本階段找到的最高嚴重度是「一個遙測端點忘了加授權」與「5 個頁面殘留 token 落地程式碼」，兩者都已修。
真正的風險集中在**無法在本階段驗證的後端行為**——那 27 項全部列在 `BACKEND_PENDING_TESTS.md`。
