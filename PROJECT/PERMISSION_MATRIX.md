# Phase 5.2 權限矩陣（PERMISSION MATRIX）

* 後端路由：**269** 條（來源 `src/adapters/admin_web/mod.rs::build_admin_router`，由 `tools/phase52_static_audit.py` 解析）
* 前端路由：**55** 條（`src/adapters/admin_web/static/workspace/routes.json`）
* 分類方式：**逐個 handler 讀原始碼**，找出實際的授權呼叫（`authorize`／`authorize_any`／`require_admin`／`is_admin`／分享簽章／代理 grant），並追一層委派（`*_inner`）。不是靠命名慣例猜。

## 1. 角色模型

| 角色 | 取得方式 | 可做的事 | 程式碼依據 |
|---|---|---|---|
| 訪客（未登入） | — | 讀公開頁（`/`、robots、sitemap、靜態資產）、OIDC 401 端點、繳交 API 前的登入端點 | 路由分類 `public`／`public?`（逐條人工判定，見 §4） |
| 分享連結持有者 | `/pub/share`、`/pub/office` 簽章 | 讀「那一份」被分享的檔案；有密碼者需先 `POST /pub/share/unlock` | `share_sig_v2`（HMAC-SHA256，綁 path+exp+sid）、撤銷清單、解鎖 cookie `Path=/pub` |
| 一般使用者（session） | 帳號密碼／Passkey 登入 | 自己的作業、課表、通知設定、裝置；`resolve_targets` 只允許 `session.account_id` | `authorize()`、`resolve_targets()`、`resolve_homework_target()` |
| 檢視者（viewer） | 管理員設定 `set_viewer` | 文件宣稱「所有 POST /admin/api/* 一律 403」，**實作僅逐端點限制**（F-52-03） | 註解引用的 `require_viewer_readonly_middleware` 不存在 |
| 管理員 | `is_admin` 帳號 | 全部管理 API（帳號增修、黑名單、停權、分享撤銷、檔案寫入、runtime 設定…） | 各 handler 內 `if !session.is_admin { unauthorized }`／`require_admin()` |
| 代理授權（tc-go） | `/admin/tc-go` 簽發的 grant + ticket cookie | 只走 iClass 反向代理路徑；只接受獨立代理網域 + HTTPS | `consume_tc_grant`、`tc_grant_active`、`tc_ticket_from_cookie` |

## 2. 路由分類統計

| 分類 | 路由數 | 意義 |
|---|---|---|
| admin | 118 | 需要有效 session **且** `is_admin` |
| session | 39 | 需要有效 session（含自本人範圍的讀寫） |
| share_token | 14 | 公開端點，但以 HMAC 簽章／解鎖 cookie 限定單一檔案 |
| proxy_token | 7 | iClass 代理 grant／ticket |
| public | 80 | 真正公開（含靜態資產） |
| public? | 11 | 掃描器找不到授權呼叫 → 全部人工判定（見 §4） |

## 3. 全域中介層順序（由外到內）

```
 1. axum::middleware::from_fn_with_state
 2. axum::middleware::from_fn_with_state
 3. session_cookie_to_query_middleware
 4. https_redirect_middleware
 5. axum::middleware::from_fn_with_state
 6. axum::middleware::from_fn_with_state
 7. axum::middleware::from_fn_with_state
 8. axum::middleware::from_fn_with_state
 9. sanitize_forwarded_headers_middleware
10. no_compression_for_file_streams_middleware
11. noindex_private_paths_middleware
12. admin_security_headers_middleware
```

> 授權**不在**這些全域層裡，而是在每個 handler（以及 `admin_same_origin_middleware` 的 CSRF／同源檢查）。因此「路由有沒有授權」必須逐個 handler 讀，這正是本矩陣的做法。

## 4. 需要人工判定的路由（掃描器找不到授權呼叫；修復前 12 條、修復後 11 條）

| 路由 | 判定 | 依據 |
|---|---|---|
| `GET /admin/mock` | **OK** | 只回 302 → /admin，無資料 |
| `GET /.well-known/openid-configuration` | **OK** | OIDC discovery，只回 keys:[] |
| `GET /admin/oidc/.well-known/openid-configuration` | **OK** | 同上 |
| `GET /admin/oidc/authorize` | **OK** | 一律 401（未實作授權碼流程） |
| `POST /admin/oidc/token` | **OK** | 一律 401 |
| `GET /admin/oidc/userinfo` | **OK** | 一律 401 |
| `GET /admin/oidc/jwks` | **OK** | 只回 keys:[] |
| `GET /admin/api/blacklist/status` | **OK** | 只回 {blacklisted:bool}，有 IP 速率限制 |
| `POST /admin/api/geo-restrict/request-access` | **OK** | 公開申請端點；有 IP 速率限制、body 上限、失敗一律當無 path、CSRF 豁免但同源檢查仍在 |
| `GET /admin/api/geo-restrict/access-status` | **OK** | 只回自己 IP 的申請狀態；有速率限制 |
| `POST /admin/api/passkey/login/start` | **OK** | 登入前置，設計上必須公開；有 IP 黑名單與速率限制（IP_RATE_LIMIT_MAX_ATTEMPTS） |

## 5. 寫入端點（POST／PUT／PATCH／DELETE）與 CSRF

`admin_same_origin_middleware` 對所有 `/admin/api/*` 的變更方法要求：(1) 同源（`Origin`／`Sec-Fetch-Site`），(2) 若解析得到有效 session 則必須帶 `X-CSRF-Token`（HMAC-SHA256(帳號)，固定時間比較）。豁免只有 `/admin/api/logout` 與 `/admin/api/geo-restrict/request-access`（被擋的瀏覽器也要能申請／登出）。

| 方法 | 路由 | 授權分類 | 是否變更狀態 |
|---|---|---|---|
| POST | `/admin/api/action` | admin | 是 |
| POST | `/admin/api/ai/opencode/abort` | admin | 是 |
| POST | `/admin/api/ai/opencode/access` | admin | 是 |
| POST | `/admin/api/ai/opencode/chat` | admin | 是 |
| POST | `/admin/api/ai/opencode/config` | admin | 是 |
| POST | `/admin/api/ai/opencode/custom` | admin | 是 |
| POST | `/admin/api/ai/opencode/models` | admin | 是 |
| POST | `/admin/api/ai/opencode/sessions` | admin | 是 |
| POST | `/admin/api/ai/summarize` | session | 是 |
| POST | `/admin/api/blacklist/block` | admin | 是 |
| POST | `/admin/api/blacklist/fingerprints/release` | admin | 是 |
| POST | `/admin/api/blacklist/fingerprints/revoke` | admin | 是 |
| POST | `/admin/api/blacklist/unblock` | admin | 是 |
| POST | `/admin/api/bulletins/admin` | admin | 是 |
| POST | `/admin/api/bulletins/admin/delete` | admin | 是 |
| POST | `/admin/api/bulletins/read` | session | 是 |
| POST | `/admin/api/bulletins/test` | session | 是 |
| POST | `/admin/api/bulletins/translate` | session | 是 |
| POST | `/admin/api/class_reminder` | admin | 是 |
| POST | `/admin/api/client-log` | session | 是 |
| POST | `/admin/api/credits/sync/run` | admin | 是 |
| POST | `/admin/api/detection-schedule` | admin | 是 |
| POST | `/admin/api/devices/revoke` | session | 是 |
| POST | `/admin/api/digest/preference` | session | 是 |
| POST | `/admin/api/files/delete` | admin | 是 |
| POST | `/admin/api/files/mkdir` | admin | 是 |
| POST | `/admin/api/files/move` | admin | 是 |
| POST | `/admin/api/files/preview-log` | session | 是 |
| POST | `/admin/api/files/rename` | admin | 是 |
| POST | `/admin/api/files/rmdir` | admin | 是 |
| POST | `/admin/api/files/share-link2` | admin | 是 |
| POST | `/admin/api/files/upload` | admin | 是 |
| POST | `/admin/api/geo-restrict/request-access` | public? | 是 |
| POST | `/admin/api/geo-restrict/requests/approve` | admin | 是 |
| POST | `/admin/api/geo-restrict/requests/clear-all` | admin | 是 |
| POST | `/admin/api/geo-restrict/requests/dismiss` | admin | 是 |
| POST | `/admin/api/geo-restrict/set` | admin | 是 |
| POST | `/admin/api/homework/complete` | admin | 是 |
| POST | `/admin/api/homework/ladder` | admin | 是 |
| POST | `/admin/api/homework/submit` | admin | 是 |
| POST | `/admin/api/homework/test-notification` | session | 是 |
| POST | `/admin/api/hosting-restrict/set` | admin | 是 |
| POST | `/admin/api/login` | admin | 是 |
| POST | `/admin/api/logout` | session | 是 |
| POST | `/admin/api/mock/start` | admin | 是 |
| POST | `/admin/api/notifications/preferences` | admin | 是 |
| POST | `/admin/api/passkey/login/finish` | admin | 是 |
| POST | `/admin/api/passkey/login/start` | public? | 是 |
| POST | `/admin/api/passkey/register/finish` | session | 是 |
| POST | `/admin/api/passkey/register/start` | session | 是 |
| POST | `/admin/api/password` | admin | 是 |
| POST | `/admin/api/push/rotate` | session | 是 |
| POST | `/admin/api/push/subscribe` | session | 是 |
| POST | `/admin/api/push/test` | session | 是 |
| POST | `/admin/api/push/unsubscribe` | session | 是 |
| POST | `/admin/api/radar` | admin | 是 |
| POST | `/admin/api/radar/input` | admin | 是 |
| POST | `/admin/api/rest-days` | admin | 是 |
| POST | `/admin/api/session/refresh` | admin | 是 |
| POST | `/admin/api/shares/revoke` | admin | 是 |
| POST | `/admin/api/suspensions/clear` | admin | 是 |
| POST | `/admin/api/suspensions/set` | admin | 是 |
| POST | `/admin/api/timetable/clear` | admin | 是 |
| POST | `/admin/api/timetable/import` | admin | 是 |
| POST | `/admin/api/timetable/sync/run` | admin | 是 |
| POST | `/admin/api/timetable/sync/toggle` | admin | 是 |
| POST | `/admin/api/timetable/templates/apply` | admin | 是 |
| POST | `/admin/api/timetable/templates/save` | admin | 是 |
| POST | `/admin/logout` | session | 是 |
| POST | `/admin/oidc/token` | public? | 是 |
| POST | `/csp-report` | public | 是 |
| POST | `/pub/preview-log` | share_token | 是 |
| POST | `/pub/share/unlock` | share_token | 是 |

## 6. 前端 55 條路由 × 角色

`permission` 欄位是前端路由表自己的宣告；實際守門一律在後端 handler。「最嚴後端端點」是該頁主要 API 的分類，用來說明「就算前端只做顯示，資料仍受後端保護」。

| # | 路由 | URL | permission | 外殼 | 最嚴後端端點分類 |
|---|---|---|---|---|---|
| 1 | `landing` | `/` | public | brand | 見 §5／§7 |
| 2 | `entry` | `/admin` | handler | entry | 見 §5／§7 |
| 3 | `overview` | `/admin#overview` | session | workspace | 見 §5／§7 |
| 4 | `accounts` | `/admin#accounts` | handler | workspace | 見 §5／§7 |
| 5 | `materials-view` | `/admin#materials` | handler | workspace | 見 §5／§7 |
| 6 | `attendance` | `/admin#rollcall` | session | workspace | 見 §5／§7 |
| 7 | `timetable-view` | `/admin#timetable` | handler | workspace | 見 §5／§7 |
| 8 | `maintenance` | `/admin#maintenance` | admin | workspace | 見 §5／§7 |
| 9 | `dashboard` | `/admin/dashboard` | session | workspace | 見 §5／§7 |
| 10 | `me` | `/admin/me` | session | workspace | 見 §5／§7 |
| 11 | `files` | `/admin/files` | handler | shell | 見 §5／§7 |
| 12 | `file-preview` | `/admin/api/files/preview` | handler | document | 見 §5／§7 |
| 13 | `file-office` | `/admin/api/files/office-embed` | handler | document | 見 §5／§7 |
| 14 | `file-download` | `/admin/api/files/download` | handler | native | 見 §5／§7 |
| 15 | `radar` | `/admin/radar` | admin | shell | 見 §5／§7 |
| 16 | `radar-input` | `/admin/radar/input` | handler | shell | 見 §5／§7 |
| 17 | `timetable` | `/admin/timetable` | handler | shell | 見 §5／§7 |
| 18 | `homework` | `/admin/homework` | handler | shell | 見 §5／§7 |
| 19 | `homework-alias` | `/homework` | handler | workspace | 見 §5／§7 |
| 20 | `bulletins` | `/admin/bulletins` | handler | shell | 見 §5／§7 |
| 21 | `credits` | `/admin/credits` | handler | shell | 見 §5／§7 |
| 22 | `shares` | `/admin/shares` | admin | shell | 見 §5／§7 |
| 23 | `detection-schedule` | `/admin/detection-schedule` | handler | shell | 見 §5／§7 |
| 24 | `settings` | `/admin/settings` | session | shell | 見 §5／§7 |
| 25 | `notifications` | `/admin/notifications` | handler | shell | 見 §5／§7 |
| 26 | `passkey` | `/admin/passkey` | handler | workspace | 見 §5／§7 |
| 27 | `password` | `/admin/password` | handler | workspace | 見 §5／§7 |
| 28 | `devices` | `/admin/devices` | handler | shell | 見 §5／§7 |
| 29 | `rest-days` | `/admin/rest-days` | handler | shell | 見 §5／§7 |
| 30 | `update-times` | `/admin/update-times` | handler | shell | 見 §5／§7 |
| 31 | `push-status` | `/admin/push-status` | handler | workspace | 見 §5／§7 |
| 32 | `ai` | `/admin/ai` | handler | shell | 見 §5／§7 |
| 33 | `health` | `/admin/health` | admin | shell | 見 §5／§7 |
| 34 | `logs` | `/admin/logs` | admin | shell | 見 §5／§7 |
| 35 | `activity` | `/admin/activity` | handler | shell | 見 §5／§7 |
| 36 | `blacklist` | `/admin/blacklist` | admin | shell | 見 §5／§7 |
| 37 | `suspensions` | `/admin/suspensions` | admin | shell | 見 §5／§7 |
| 38 | `mock` | `/admin/mock` | handler | native | 見 §5／§7 |
| 39 | `share-public` | `/pub/share` | share | brand | 見 §5／§7 |
| 40 | `share-unlock` | `/pub/share/unlock` | share | brand | 見 §5／§7 |
| 41 | `office-public` | `/pub/office` | share | document | 見 §5／§7 |
| 42 | `logout` | `/admin/logout` | handler | native | 見 §5／§7 |
| 43 | `oidc` | `/admin/oidc/authorize` | handler | native | 見 §5／§7 |
| 44 | `proxy-entry` | `/admin/tc-go` | handler | proxy | 見 §5／§7 |
| 45 | `proxy` | `/tc/{*path}` | handler | proxy | 見 §5／§7 |
| 46 | `proxy-course` | `/course/{*path}` | handler | proxy | 見 §5／§7 |
| 47 | `proxy-upload` | `/uploads/{*path}` | handler | proxy | 見 §5／§7 |
| 48 | `proxy-bulletins` | `/bulletin-list` | handler | proxy | 見 §5／§7 |
| 49 | `proxy-bulletins-desc` | `/bulletin-list/{*path}` | handler | proxy | 見 §5／§7 |
| 50 | `scanner` | `/scanner` | tool | brand | 見 §5／§7 |
| 51 | `number` | `/number` | tool | brand | 見 §5／§7 |
| 52 | `radar-tool` | `/radar` | tool | brand | 見 §5／§7 |
| 53 | `blocked` | `None` | handler | brand | 見 §5／§7 |
| 54 | `geo-blocked` | `None` | handler | brand | 見 §5／§7 |
| 55 | `hosting-blocked` | `None` | handler | brand | 見 §5／§7 |

## 7. 高風險端點與其防護（逐條對照）

| 端點 | 風險 | 實際防護（原始碼位置） |
|---|---|---|
| `GET /admin/api/files/download` | IDOR／路徑穿越 | `session_materials_root(session)` 以**本人**帳號推導根目錄；`safe_relative_path` 拒絕絕對路徑／`..`／磁碟機代號／NUL／控制字元；`secure_existing_material_path` 再 canonicalize 並確認仍在 root 內、拒絕 symlink；Linux 用 `openat(O_NOFOLLOW)` 開檔 |
| `GET /admin/api/files/preview` | 同上 + XSS（HTML 預覽） | 同上；回應另有 `nosniff`、內容型別嗅探與 framable 限制 |
| `GET /admin/api/homework/file`／`attachment` | IDOR（他人作業附件） | `resolve_homework_target()`：非管理員帶別的 `account_id` 直接 401 |
| `GET /pub/share` | 未授權取得檔案 | `verify_share_sig_v2`（HMAC 綁 path/exp/sid）+ `share_snapshot_by_sid` 比對 path + 撤銷清單 |
| `POST /pub/share/unlock` | 密碼暴力破解 | 三層速率限制（IP 60s、每分享 20 次/15min、全域 120 次/60s）+ Argon2 + 每次嘗試寫 `share_access_append` |
| `GET /pub/office` | 任意檔案讀取 | `verify_office_sig`（HMAC 綁 path+exp，獨立 purpose 字串） |
| `POST /admin/api/action` | 權限提升 | 敏感 action 需 `is_admin`；其餘由 `resolve_targets` 限制在本人帳號 |
| `GET /tc/{*path}` 等代理 | SSRF／CSRF 轉發 | 只允許獨立代理網域 + HTTPS；上游 base 取自 config；非 GET 需同源 `Origin` + 代理 CSRF token + `Sec-Fetch-Site: same-origin` |
| `POST /admin/api/ai/opencode/chat` | 提示注入／越權模型呼叫 | 需 admin session；`authorize_caller` 另驗 allowlist |
| `POST /admin/api/client-log` | 日誌注入／DoS | 需 session；每帳號每分鐘上限；欄位全部 `sanitize_client_field` 截斷 |

## 8. 前端 55 條路由的角色對照（Phase 5.1 覆蓋沿用）

Phase 5.1 的 `FUNCTIONAL_COVERAGE.md` 已逐條列出 55 條路由的功能覆蓋與 BLOCKED 原因；本階段補的是「權限邊界」：該表的 `BLOCKED` 條目同時代表**權限無法在 fixture 驗證**，已全部納入 `BACKEND_PENDING_TESTS.md`。

